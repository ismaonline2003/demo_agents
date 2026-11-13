from __future__ import annotations
import uuid
from pgvector.sqlalchemy import Vector
from sqlalchemy import String, Integer, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.models.base import Base


class Knowledge(Base):
    __tablename__ = "knowledge"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    gemini_embedding_2_vector: Mapped[list[float] | None] = mapped_column(Vector(3072), nullable=True)
    create_date: Mapped[str] = mapped_column(String, nullable=False)

    chunks: Mapped[list[KnowledgeChunk]] = relationship(
        "KnowledgeChunk", back_populates="knowledge", cascade="all, delete-orphan", lazy="selectin"
    )


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    knowledge_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    gemini_embedding_2_vector: Mapped[list[float] | None] = mapped_column(Vector(3072), nullable=True)

    knowledge: Mapped[Knowledge] = relationship("Knowledge", back_populates="chunks")
