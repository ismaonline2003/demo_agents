import os
from dotenv import load_dotenv
from langchain_core.tools import StructuredTool
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from api.db import AsyncSessionLocal
from api.models import Knowledge, KnowledgeChunk
from utils.embeddings import get_embedding_client
from utils.async_runner import run_async_safe

load_dotenv()


def _format_knowledge_chunks(chunks: list[KnowledgeChunk]) -> str:
    """Formats retrieved knowledge chunks into structured text for LLM consumption."""
    if not chunks:
        return "No relevant information found in the knowledge base documents."

    sections = []
    for chunk in chunks:
        doc_name = chunk.knowledge.name if chunk.knowledge else "Company Document"
        content = chunk.content.strip()
        sections.append(f"[{doc_name} - Chunk {chunk.chunk_index + 1}]\n{content}")

    header = "****RELEVANT INFORMATION FROM KNOWLEDGE BASE****\n\n"
    return header + "\n\n---\n\n".join(sections)


async def asearch_knowledge(query: str, limit: int = 3) -> str:
    """Searches for relevant information chunks in the knowledge base using semantic similarity.

    Args:
        query: Question, topic, or customer inquiry (e.g., 'return policy', 'warranty duration', 'store hours').
        limit: Maximum number of relevant chunks to retrieve (default 3).
    """
    if not query or not query.strip():
        return "Please provide a query or question to search the knowledge documents."

    # Clamp limit between 1 and 10
    effective_limit = max(1, min(limit or 3, 10))

    try:
        embed_client = get_embedding_client()
        query_vector = await embed_client.aembed_query(query.strip())

        async with AsyncSessionLocal() as session:
            stmt = (
                select(KnowledgeChunk)
                .options(joinedload(KnowledgeChunk.knowledge))
                .where(KnowledgeChunk.gemini_embedding_2_vector.is_not(None))
                .order_by(KnowledgeChunk.gemini_embedding_2_vector.cosine_distance(query_vector))
                .limit(effective_limit)
            )
            result = await session.execute(stmt)
            chunks = list(result.scalars().all())

            return _format_knowledge_chunks(chunks)

    except Exception as e:
        print(f"Error searching knowledge base: {e}")
        return "An error occurred while searching the knowledge base."


def sync_search_knowledge(query: str, limit: int = 3) -> str:
    return run_async_safe(asearch_knowledge(query=query, limit=limit))


search_knowledge = StructuredTool.from_function(
    func=sync_search_knowledge,
    coroutine=asearch_knowledge,
    name="search_knowledge",
    description=(
        "Searches and extracts relevant information from company documents, policies, and knowledge base. "
        "Use this when the customer asks about warranty policies, returns or exchanges, terms and conditions, "
        "business hours, technical support, frequently asked questions (FAQs), or institutional store information. "
        "Pass the customer's specific question or query in 'query'."
    ),
)
