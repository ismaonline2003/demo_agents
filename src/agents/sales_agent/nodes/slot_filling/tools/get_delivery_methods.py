import os
from dotenv import load_dotenv
from langchain_core.tools import StructuredTool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.db import AsyncSessionLocal
from api.models import DeliveryMethod
from utils.embeddings import get_embedding_client
from utils.async_runner import run_async_safe

load_dotenv()


def _format_delivery_methods(methods: list[DeliveryMethod]) -> str:
    """Formats delivery methods into clear human and LLM-friendly categories."""
    if not methods:
        return "No delivery or shipping methods are currently registered in the system."

    pickups = []
    deliveries = []
    shippings = []
    others = []

    for dm in methods:
        entry = f"- {dm.address or 'No address specified'}"
        if dm.google_maps_link:
            entry += f"\n  Location (Maps): {dm.google_maps_link}"

        m_type = (dm.method or "").lower()
        if m_type == "pickup":
            pickups.append(entry)
        elif m_type == "delivery":
            deliveries.append(entry)
        elif m_type in ("shipping", "other", "courier"):
            shippings.append(entry)
        else:
            others.append(entry)

    sections = []
    if pickups:
        sections.append("****STORE PICKUP****\n\n" + "\n\n".join(pickups))
    if deliveries:
        sections.append("****HOME DELIVERY****\n\n" + "\n\n".join(deliveries))
    if shippings:
        sections.append("****NATIONAL SHIPPING / COURIER (ZOOM / MRW)****\n\n" + "\n\n".join(shippings))
    if others:
        sections.append("****OTHER DELIVERY OPTIONS****\n\n" + "\n\n".join(others))

    return "\n\n".join(sections) if sections else "No active delivery methods."


async def aget_delivery_methods(query: str = "") -> str:
    """Fetches delivery methods from the database.
    
    If query is provided, uses semantic search (cosine distance on gemini_embedding_2_vector).
    Otherwise, returns all configured delivery methods grouped by category.
    """
    try:
        async with AsyncSessionLocal() as session:
            # If query is specified, attempt semantic search using gemini_embedding_2_vector
            if query and query.strip():
                try:
                    embed_client = get_embedding_client()
                    query_vector = await embed_client.aembed_query(query.strip())
                    stmt = (
                        select(DeliveryMethod)
                        .where(DeliveryMethod.gemini_embedding_2_vector.is_not(None))
                        .order_by(DeliveryMethod.gemini_embedding_2_vector.cosine_distance(query_vector))
                        .limit(4)
                    )
                    result = await session.execute(stmt)
                    matched = list(result.scalars().all())
                    if matched:
                        return _format_delivery_methods(matched)
                except Exception:
                    # Fallback to query all if vector search encounters any issue
                    pass

            # Standard query: fetch all delivery methods
            stmt = select(DeliveryMethod).order_by(DeliveryMethod.method.asc())
            result = await session.execute(stmt)
            methods = list(result.scalars().all())

            return _format_delivery_methods(methods)

    except Exception as e:
        return f"Error consultando métodos de entrega: {str(e)}"


def sync_get_delivery_methods(query: str = "") -> str:
    return run_async_safe(aget_delivery_methods(query=query))


get_delivery_methods = StructuredTool.from_function(
    func=sync_get_delivery_methods,
    coroutine=aget_delivery_methods,
    name="get_delivery_methods",
    description=(
        "Retrieves available delivery methods, physical store pickup locations, or shipping options. "
        "Use this when the customer asks how to receive their order, if home delivery is available, where the store is located, "
        "or if national couriers/shipping are offered (e.g., ZOOM, MRW). "
        "Pass 'query' with the desired option (e.g., 'store pickup', 'delivery', 'zoom shipping') or leave empty to retrieve all options."
    ),
)
