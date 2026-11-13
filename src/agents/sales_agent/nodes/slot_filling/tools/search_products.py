import os
import json
from dotenv import load_dotenv
from langchain_core.tools import StructuredTool
from sqlalchemy import select

from api.db import AsyncSessionLocal
from api.models import Product
from utils.embeddings import get_embedding_client
from utils.async_runner import run_async_safe

load_dotenv()


async def asearch_products(query: str, limit: int = 4) -> str:
    """Searches for products in the PostgreSQL database using embeddings.

    Args:
        query: Search term, specifications, or description of the product sought by the customer.
        limit: Maximum number of relevant products to return (default 4).
    """
    if not query or not query.strip():
        return "Please provide a product search term."

    effective_limit = max(1, min(limit or 4, 10))

    try:
        embed_client = get_embedding_client()
        query_vector = await embed_client.aembed_query(query.strip())

        async with AsyncSessionLocal() as session:
            stmt = (
                select(Product)
                .where(Product.gemini_embedding_2_vector.is_not(None))
                .order_by(Product.gemini_embedding_2_vector.cosine_distance(query_vector))
                .limit(effective_limit)
            )
            result = await session.execute(stmt)
            products = list(result.scalars().all())

            if not products:
                return "No products found matching the search."

            products_found = []
            for p in products:
                if p.stock is not None and p.stock <= 0:
                    continue

                products_found.append({
                    "id": p.id,
                    "name": p.name,
                    "unit_price": p.unit_price,
                    "stock": p.stock,
                    "included_taxes": p.included_taxes,
                })

            if not products_found:
                return "Similar products were found but are currently out of stock."

            return json.dumps(products_found, ensure_ascii=False, indent=2)

    except Exception as e:
        return f"Error querying product catalog: {str(e)}"


def sync_search_products(query: str, limit: int = 4) -> str:
    return run_async_safe(asearch_products(query=query, limit=limit))


search_products = StructuredTool.from_function(
    func=sync_search_products,
    coroutine=asearch_products,
    name="search_products",
    description="Search for available products in the catalog by semantic similarity (name, category, specs, description). Returns id, name, unit_price, and stock.",
)