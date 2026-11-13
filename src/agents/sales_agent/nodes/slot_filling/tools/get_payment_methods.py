import os
from dotenv import load_dotenv
from langchain_core.tools import StructuredTool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.db import AsyncSessionLocal
from api.models import PaymentMethod
from utils.embeddings import get_embedding_client
from utils.async_runner import run_async_safe

load_dotenv()


def _format_payment_methods(methods: list[PaymentMethod]) -> str:
    """Formats payment methods into clear human and LLM-friendly categories."""
    if not methods:
        return "No payment methods are currently registered in the system."

    mobile_pay = []
    bank_transfers = []
    binance = []
    cash = []
    others = []

    for pm in methods:
        entry = f"- {pm.name}"
        if pm.details:
            entry += f"\n  Details: {pm.details}"

        m_type = (pm.method or "").lower()
        if m_type == "mobile_pay":
            mobile_pay.append(entry)
        elif m_type == "bank_transfer":
            bank_transfers.append(entry)
        elif m_type in ("binance", "crypto"):
            binance.append(entry)
        elif m_type == "cash":
            cash.append(entry)
        else:
            others.append(entry)

    sections = []
    if mobile_pay:
        sections.append("****MOBILE PAYMENT (PAGO MÓVIL)****\n\n" + "\n\n".join(mobile_pay))
    if bank_transfers:
        sections.append("****BANK TRANSFER****\n\n" + "\n\n".join(bank_transfers))
    if binance:
        sections.append("****BINANCE PAY / CRYPTO****\n\n" + "\n\n".join(binance))
    if cash:
        sections.append("****CASH****\n\n" + "\n\n".join(cash))
    if others:
        sections.append("****OTHER PAYMENT METHODS****\n\n" + "\n\n".join(others))

    return "\n\n".join(sections) if sections else "No active payment methods."


async def aget_payment_methods(query: str = "") -> str:
    """Fetches payment methods from the database.
    
    If query is provided, uses semantic search (cosine distance on gemini_embedding_2_vector).
    Otherwise, returns all configured payment methods grouped by category.
    """
    try:
        async with AsyncSessionLocal() as session:
            # If query is specified, attempt semantic search using gemini_embedding_2_vector
            if query and query.strip():
                try:
                    embed_client = get_embedding_client()
                    query_vector = await embed_client.aembed_query(query.strip())
                    stmt = (
                        select(PaymentMethod)
                        .where(PaymentMethod.gemini_embedding_2_vector.is_not(None))
                        .order_by(PaymentMethod.gemini_embedding_2_vector.cosine_distance(query_vector))
                        .limit(4)
                    )
                    result = await session.execute(stmt)
                    matched = list(result.scalars().all())
                    if matched:
                        return _format_payment_methods(matched)
                except Exception:
                    # Fallback to query all if vector search encounters any issue
                    pass

            # Standard query: fetch all payment methods
            stmt = select(PaymentMethod).order_by(PaymentMethod.name.asc())
            result = await session.execute(stmt)
            methods = list(result.scalars().all())

            return _format_payment_methods(methods)

    except Exception as e:
        return f"Error consultando métodos de pago: {str(e)}"


def sync_get_payment_methods(query: str = "") -> str:
    return run_async_safe(aget_payment_methods(query=query))


get_payment_methods = StructuredTool.from_function(
    func=sync_get_payment_methods,
    coroutine=aget_payment_methods,
    name="get_payment_methods",
    description=(
        "Retrieves active payment methods, bank accounts, mobile payment (Pago Móvil), cash, or Binance Pay details. "
        "Use this when the customer asks how to pay, requests bank details, or asks if a specific payment method is accepted. "
        "Pass 'query' with the payment method sought (e.g., 'mobile pay', 'binance', 'cash') or leave empty to retrieve all."
    ),
)
