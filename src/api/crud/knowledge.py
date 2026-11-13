from datetime import date as date_type
import os
from pathlib import Path
import re
import uuid
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.knowledge import Knowledge, KnowledgeChunk
from utils.embeddings import get_embedding_client

ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt"}


def get_knowledge_storage_dir() -> Path:
    """Returns and ensures the directory path for storing knowledge documents."""
    path_str = os.getenv("KNOWLEDGE_STORAGE_PATH", "./storage/knowledge")
    storage_path = Path(path_str).resolve()
    storage_path.mkdir(parents=True, exist_ok=True)
    return storage_path


def extract_text_from_file(file_path: Path) -> str:
    """Extracts raw text content from PDF, Markdown or Text files."""
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        import pypdf
        reader = pypdf.PdfReader(str(file_path))
        text_pages = []
        for page in reader.pages:
            content = page.extract_text()
            if content:
                text_pages.append(content)
        return "\n\n".join(text_pages)
    elif suffix in (".md", ".txt"):
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file extension '{suffix}'. Allowed: {ALLOWED_EXTENSIONS}")


async def get_knowledge(db: AsyncSession, knowledge_id: str, include_chunks: bool = False) -> Knowledge | None:
    stmt = select(Knowledge).where(Knowledge.id == knowledge_id)
    if include_chunks:
        stmt = stmt.options(selectinload(Knowledge.chunks))
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_all_knowledge(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[Knowledge]:
    stmt = (
        select(Knowledge)
        .options(selectinload(Knowledge.chunks))
        .order_by(Knowledge.create_date.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def save_uploaded_file(filename: str, file_bytes: bytes) -> str:
    """Saves uploaded file bytes to the configured storage path with a unique prefix."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Invalid file type '{ext}'. Allowed extensions are: {', '.join(ALLOWED_EXTENSIONS)}")

    storage_dir = get_knowledge_storage_dir()
    clean_stem = re.sub(r"[^a-zA-Z0-9_\-]", "_", Path(filename).stem)
    unique_filename = f"{uuid.uuid4().hex[:8]}_{clean_stem}{ext}"
    target_path = storage_dir / unique_filename

    with open(target_path, "wb") as f:
        f.write(file_bytes)

    return str(target_path)


async def create_knowledge(db: AsyncSession, name: str, file_path: str) -> Knowledge:
    new_doc = Knowledge(
        id=str(uuid.uuid4()),
        name=name,
        file_path=file_path,
        create_date=date_type.today().isoformat(),
    )
    db.add(new_doc)
    await db.commit()
    await db.refresh(new_doc)
    return new_doc


async def update_knowledge(
    db: AsyncSession,
    knowledge: Knowledge,
    name: str | None = None,
    new_file_path: str | None = None,
) -> Knowledge:
    if name:
        knowledge.name = name

    if new_file_path:
        # Delete old file from storage if it exists
        old_path = Path(knowledge.file_path)
        if old_path.exists() and str(old_path) != new_file_path:
            try:
                old_path.unlink()
            except OSError:
                pass

        knowledge.file_path = new_file_path
        knowledge.gemini_embedding_2_vector = None
        # Remove previously extracted chunks since file content changed
        knowledge.chunks.clear()

    await db.commit()
    await db.refresh(knowledge)
    return knowledge


async def delete_knowledge(db: AsyncSession, knowledge: Knowledge) -> None:
    # Delete file from storage
    file_on_disk = Path(knowledge.file_path)
    if file_on_disk.exists():
        try:
            file_on_disk.unlink()
        except OSError:
            pass

    await db.delete(knowledge)
    await db.commit()


async def embed_single_knowledge_document(db: AsyncSession, doc: Knowledge) -> int:
    """Extracts text from knowledge document, splits into chunks, and computes embeddings."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    file_path = Path(doc.file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File '{doc.file_path}' not found on server disk.")

    raw_text = extract_text_from_file(file_path)
    if not raw_text.strip():
        return 0

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    chunks_text = splitter.split_text(raw_text)
    if not chunks_text:
        return 0

    embed_client = get_embedding_client()

    # Document-level summary vector (using first chunk or truncated header)
    doc_header = raw_text[:1000]
    doc_vector = await embed_client.aembed_query(doc_header)
    doc.gemini_embedding_2_vector = doc_vector

    # Batch embed chunks
    chunk_vectors = await embed_client.aembed_documents(chunks_text)

    # Clear previous chunks directly
    await db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.knowledge_id == doc.id))

    new_chunks = [
        KnowledgeChunk(
            id=str(uuid.uuid4()),
            knowledge_id=doc.id,
            chunk_index=idx,
            content=text_chunk,
            gemini_embedding_2_vector=vec,
        )
        for idx, (text_chunk, vec) in enumerate(zip(chunks_text, chunk_vectors))
    ]
    db.add_all(new_chunks)

    await db.commit()
    return len(chunk_vectors)


async def embed_knowledge(
    db: AsyncSession,
    knowledge_id: str | None = None,
    force: bool = False,
) -> dict:
    """Embeds knowledge documents and their chunks into pgvector with gemini-embedding-2."""
    if knowledge_id:
        doc = await get_knowledge(db, knowledge_id, include_chunks=True)
        if not doc:
            raise ValueError(f"Knowledge document with id '{knowledge_id}' not found.")

        chunks_count = await embed_single_knowledge_document(db, doc)
        return {
            "total_documents_processed": 1,
            "total_chunks_processed": chunks_count,
            "message": f"Successfully generated {chunks_count} chunks with embeddings for document '{doc.name}'",
            "updated_knowledge_ids": [doc.id],
        }

    stmt = select(Knowledge).options(selectinload(Knowledge.chunks))
    if not force:
        stmt = stmt.where(Knowledge.gemini_embedding_2_vector.is_(None))

    result = await db.execute(stmt)
    docs = list(result.scalars().all())

    total_chunks = 0
    updated_ids: list[str] = []

    for doc in docs:
        file_path = Path(doc.file_path)
        if not file_path.exists():
            continue

        c_count = await embed_single_knowledge_document(db, doc)
        total_chunks += c_count
        updated_ids.append(doc.id)

    return {
        "total_documents_processed": len(updated_ids),
        "total_chunks_processed": total_chunks,
        "message": f"Successfully processed {len(updated_ids)} document(s) and {total_chunks} chunk(s).",
        "updated_knowledge_ids": updated_ids,
    }
