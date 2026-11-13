from __future__ import annotations
import uuid
from typing import TYPE_CHECKING
from pgvector.sqlalchemy import Vector
from sqlalchemy import String, Float, Integer
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.models.base import Base

if TYPE_CHECKING:
    from api.models.sale_order import SaleOrderLine


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    included_taxes: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    gemini_embedding_2_vector: Mapped[list[float] | None] = mapped_column(Vector(3072), nullable=True)

    order_lines: Mapped[list[SaleOrderLine]] = relationship("SaleOrderLine", back_populates="product")
