import os
from dotenv import load_dotenv
import json
import uuid
from langchain.chat_models.base import init_chat_model
from agents.sales_agent.state import State
from agents.sales_agent.nodes.sale_order_generator.prompt import template
from agents.sales_agent.nodes.sale_order_generator.schemas import (
    ClientInfo,
    ProductInfo,
    PaymentMethodInfo,
    DeliveryInfo,
    CurrencyRateInfo,
    SaleOrderLine,
    SaleOrderGeneratorData,
)
from api.db import AsyncSessionLocal
from api.crud.sale_order import calculate_line_amounts, upsert_sale_order
from utils.async_runner import run_async_safe

load_dotenv()

LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.8-flash")

llm = init_chat_model(
    model=LLM_MODEL,
    temperature=0
)
llm_with_structured_output = llm.with_structured_output(schema=SaleOrderGeneratorData)


def sale_order_generator(state: State):
    history = state.get("messages", [])[-30:]
    company_name = state.get("company_name", "") or "our store"

    # 1. Get previous order from state (if exists)
    current_order = state.get("sale_order")
    current_order_str = (
        json.dumps(current_order, indent=2, ensure_ascii=False) 
        if current_order else "None (no previous order yet)"
    )

    # 2. Format prompt with previous order
    SYSTEM_PROMPT = template.format(
        company_name=company_name,
        current_order=current_order_str
    )

    # 3. Invoke LLM to extract or update the sale order structure
    llm_call: SaleOrderGeneratorData = llm_with_structured_output.invoke(
        [("system", SYSTEM_PROMPT)] + history
    )

    order_data = llm_call.model_dump()

    # Preserve order ID across turns
    if current_order and current_order.get("id"):
        order_data["id"] = current_order["id"]

    # Incorporate slots from state if missing in extraction
    if not order_data.get("client_data"):
        order_data["client_data"] = {}
    if not order_data["client_data"].get("name") and state.get("customer_name"):
        order_data["client_data"]["name"] = state["customer_name"]
    if not order_data["client_data"].get("phone") and state.get("customer_phone"):
        order_data["client_data"]["phone"] = state["customer_phone"]
    if not order_data["client_data"].get("address") and state.get("customer_address"):
        order_data["client_data"]["address"] = state["customer_address"]
    if not order_data["client_data"].get("rif_ci") and state.get("customer_id_number"):
        order_data["client_data"]["rif_ci"] = state["customer_id_number"]

    # Recalculate mathematical amounts deterministically for all lines
    rate = (order_data.get("currency_rate") or {}).get("rate") or 1.0
    total_without_taxes_usd = 0.0
    total_with_taxes_usd = 0.0

    for line in order_data.get("lines", []):
        unit_price = float(line.get("price_unit") or (line.get("product") or {}).get("unit_price") or 0.0)
        qty = int(line.get("quantity") or 1)
        discount = float(line.get("discount") or 0.0)
        taxes = line.get("included_taxes") or []

        without_taxes_usd, without_taxes_bs, total_usd, total_bs = calculate_line_amounts(
            price_unit=unit_price,
            quantity=qty,
            discount=discount,
            included_taxes=taxes,
            currency_rate=rate,
        )
        line["price_unit"] = unit_price
        line["quantity"] = qty
        line["line_amount_without_taxes_usd"] = without_taxes_usd
        line["line_amount_without_taxes_bs"] = without_taxes_bs
        line["line_total_usd"] = total_usd
        line["line_total_bs"] = total_bs

        total_without_taxes_usd += without_taxes_usd
        total_with_taxes_usd += total_usd

    order_data["order_amount_without_taxes_usd"] = round(total_without_taxes_usd, 4)
    order_data["order_amount_without_taxes_bs"] = round(total_without_taxes_usd * rate, 4)
    order_data["order_amount_with_taxes_usd"] = round(total_with_taxes_usd, 4)
    order_data["order_amount_with_taxes_bs"] = round(total_with_taxes_usd * rate, 4)

    # 4. Persist to PostgreSQL if the order has confirmed items or an existing ID
    if order_data.get("lines") or order_data.get("id"):
        if not order_data.get("id"):
            order_data["id"] = str(uuid.uuid4())

        async def _save_order():
            async with AsyncSessionLocal() as session:
                validated_order = SaleOrderGeneratorData(**order_data)
                return await upsert_sale_order(session, validated_order)

        try:
            saved_order = run_async_safe(_save_order())
            if saved_order:
                order_data["id"] = saved_order.id
                if saved_order.client_id and not order_data["client_data"].get("id"):
                    order_data["client_data"]["id"] = saved_order.client_id
        except Exception as e:
            print(f"Warning: Failed to persist sale order to DB: {e}")

    # 5. Update State with new version of order
    new_state: State = {}
    new_state["sale_order"] = order_data

    client = llm_call.client_data
    if client:
        if client.name:
            new_state["customer_name"] = client.name
        if client.phone:
            new_state["customer_phone"] = client.phone
        if client.address:
            new_state["customer_address"] = client.address
        if client.rif_ci:
            new_state["customer_id_number"] = client.rif_ci

    return new_state
