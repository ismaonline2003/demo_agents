import uuid
from pgvector.sqlalchemy import Vector
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from api.models.base import Base


class DeliveryMethod(Base):
    __tablename__ = "delivery_methods"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    method: Mapped[str] = mapped_column(String, default="not_specified")
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    google_maps_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    gemini_embedding_2_vector: Mapped[list[float] | None] = mapped_column(Vector(3072), nullable=True)
