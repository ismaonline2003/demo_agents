import os
from dotenv import load_dotenv
from typing import Literal
from pydantic import BaseModel, Field
from langchain.chat_models.base import init_chat_model
from agents.sales_agent.state import State
from agents.sales_agent.nodes.slot_filling.prompt import template
from agents.sales_agent.nodes.slot_filling.tools import (
    search_products,
    get_payment_methods,
    get_delivery_methods,
    search_knowledge,
)

load_dotenv()

LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.8-flash")

tools = [search_products, get_payment_methods, get_delivery_methods, search_knowledge]


class SlotFillingInfo(BaseModel):
    products: list[str] = Field(default_factory=list, description="List of products the customer is interested in or mentioned")
    contact_name: str | None = Field(default=None, description="The name of the client")
    contact_phone: str | None = Field(default=None, description="The contact phone number of the client")
    contact_address: str | None = Field(default=None, description="The contact address of the client")
    contact_email: str | None = Field(default=None, description="The contact email of the client")
    contact_ci: str | None = Field(default=None, description="The contact CI (ID number) of the client")
    contact_rif: str | None = Field(default=None, description="The contact RIF of the client")
    contact_payment_method: str | None = Field(default=None, description="The payment method chosen by the client")
    contact_delivery_method: str | None = Field(default=None, description="The delivery method chosen by the client")
    contact_next_step: str = Field(description="The next step to take in the conversation")


llm = init_chat_model(
    model=LLM_MODEL,
    temperature=0
)
llm_extractor = llm.with_structured_output(schema=SlotFillingInfo)
llm_with_tools = llm.bind_tools(tools)


def slot_filling(state: State):
    # 1. Get conversation history and company name
    history = state.get("messages", [])[-30:]
    company_name = state.get("company_name", "") or "our store"
    system_prompt = template.format(company_name=company_name)

    # 2. Extract customer slots and next_step
    slots: SlotFillingInfo = llm_extractor.invoke(
        [("system", system_prompt)] + history
    )

    # 3. Check if any tool query is needed dynamically
    tool_check = llm_with_tools.invoke([("system", system_prompt)] + history)

    new_state: dict = {}
    if slots.contact_name:
        new_state["customer_name"] = slots.contact_name
    if slots.contact_phone:
        new_state["customer_phone"] = slots.contact_phone
    if slots.contact_address:
        new_state["customer_address"] = slots.contact_address
    if slots.contact_ci or slots.contact_rif:
        new_state["customer_id_number"] = slots.contact_ci or slots.contact_rif
    if slots.contact_payment_method:
        new_state["customer_payment_method"] = slots.contact_payment_method
    if slots.contact_delivery_method:
        new_state["customer_delivery_method"] = slots.contact_delivery_method

    new_state["intent"] = state.get("intent", "buy_or_inquire")
    new_state["next_step"] = slots.contact_next_step

    # If the model decided to call tools, append the AIMessage with tool_calls
    # so tools_condition can route to ToolNode
    if getattr(tool_check, "tool_calls", None):
        new_state["messages"] = [tool_check]

    return new_state