import uuid
from pgvector.sqlalchemy import Vector
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from api.models.base import Base


class PaymentMethod(Base):
    __tablename__ = "payment_methods"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    method: Mapped[str] = mapped_column(String, default="not_specified")
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    gemini_embedding_2_vector: Mapped[list[float] | None] = mapped_column(Vector(3072), nullable=True)
