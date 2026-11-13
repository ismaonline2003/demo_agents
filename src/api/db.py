import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi import Depends
from typing import Annotated
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from langgraph.checkpoint.postgres import PostgresSaver

from api.models import Base

load_dotenv()

# Read connection string from environment (supporting DATABASE_URL, SYNC_DATABASE_URL, or DB_URI)
RAW_DB_URL = os.getenv("DATABASE_URL") or os.getenv("SYNC_DATABASE_URL") or os.getenv("DB_URI", "postgresql://odoo:odoo@localhost/curso_langgraph")

# Ensure proper driver for async SQLAlchemy
if RAW_DB_URL.startswith("postgresql://"):
    ASYNC_DB_URI = RAW_DB_URL.replace("postgresql://", "postgresql+psycopg://", 1)
else:
    ASYNC_DB_URI = RAW_DB_URL

# Standard connection string for PostgresSaver (libpq/psycopg)
SYNC_DB_URI = RAW_DB_URL.replace("postgresql+psycopg_async://", "postgresql://", 1).replace("postgresql+psycopg://", "postgresql://", 1)

engine = create_async_engine(ASYNC_DB_URI, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

# Global checkpointer instance
_checkpointer: PostgresSaver | None = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _checkpointer
    # 1. Enable pgvector extension and create ORM tables if they do not exist
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        await conn.run_sync(Base.metadata.create_all)
        # Ensure migrations: add gemini_embedding_2_vector and stock columns if table already exists without them
        await conn.execute(
            text("ALTER TABLE products ADD COLUMN IF NOT EXISTS gemini_embedding_2_vector vector(3072);")
        )
        await conn.execute(
            text("ALTER TABLE products ADD COLUMN IF NOT EXISTS stock integer DEFAULT 0;")
        )
        await conn.execute(
            text("ALTER TABLE payment_methods ADD COLUMN IF NOT EXISTS gemini_embedding_2_vector vector(3072);")
        )
        await conn.execute(
            text("ALTER TABLE delivery_methods ADD COLUMN IF NOT EXISTS gemini_embedding_2_vector vector(3072);")
        )
        await conn.execute(
            text("ALTER TABLE knowledge ADD COLUMN IF NOT EXISTS gemini_embedding_2_vector vector(3072);")
        )
        await conn.execute(
            text("ALTER TABLE knowledge_chunks ADD COLUMN IF NOT EXISTS gemini_embedding_2_vector vector(3072);")
        )

    # 2. Configure LangGraph checkpointer
    with PostgresSaver.from_conn_string(SYNC_DB_URI) as checkpointer:
        _checkpointer = checkpointer
        _checkpointer.setup()
        yield

    # Cleanup engine
    await engine.dispose()

def get_checkpointer() -> PostgresSaver:
    if _checkpointer is None:
        raise RuntimeError("Checkpointer not initialized. Make sure lifespan is running.")
    return _checkpointer

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise

CheckpointerDep = Annotated[PostgresSaver, Depends(get_checkpointer)]
DbDep = Annotated[AsyncSession, Depends(get_db)]