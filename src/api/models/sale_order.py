from __future__ import annotations
import uuid
from typing import TYPE_CHECKING
from sqlalchemy import String, Float, Integer, ForeignKey, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.models.base import Base

if TYPE_CHECKING:
    from api.models.client import Client
    from api.models.product import Product


class SaleOrder(Base):
    __tablename__ = "sale_orders"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_date: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str] = mapped_column(String, default="draft")  # draft, confirmed, cancelled

    client_id: Mapped[str | None] = mapped_column(ForeignKey("clients.id", ondelete="SET NULL"), nullable=True)
    client: Mapped[Client | None] = relationship("Client", back_populates="orders")

    # Currency rate embedded info
    currency_rate_id: Mapped[str | None] = mapped_column(String, nullable=True)
    currency_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency_rate_date: Mapped[str | None] = mapped_column(String, nullable=True)

    # Delivery embedded info
    delivery_id: Mapped[str | None] = mapped_column(String, nullable=True)
    delivery_method: Mapped[str] = mapped_column(String, default="not_specified")
    delivery_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_google_maps_link: Mapped[str | None] = mapped_column(Text, nullable=True)

    observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_amount_without_taxes_usd: Mapped[float] = mapped_column(Float, default=0.0)
    order_amount_without_taxes_bs: Mapped[float] = mapped_column(Float, default=0.0)
    order_amount_with_taxes_usd: Mapped[float] = mapped_column(Float, default=0.0)
    order_amount_with_taxes_bs: Mapped[float] = mapped_column(Float, default=0.0)

    lines: Mapped[list[SaleOrderLine]] = relationship(
        "SaleOrderLine", back_populates="order", cascade="all, delete-orphan"
    )
    payment_methods: Mapped[list[SaleOrderPaymentMethod]] = relationship(
        "SaleOrderPaymentMethod", back_populates="order", cascade="all, delete-orphan"
    )


class SaleOrderLine(Base):
    __tablename__ = "sale_order_lines"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id: Mapped[str] = mapped_column(ForeignKey("sale_orders.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    
    price_unit: Mapped[float] = mapped_column(Float, default=0.0)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    included_taxes: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    discount: Mapped[float] = mapped_column(Float, default=0.0)
    line_amount_without_taxes_usd: Mapped[float] = mapped_column(Float, default=0.0)
    line_amount_without_taxes_bs: Mapped[float] = mapped_column(Float, default=0.0)
    line_total_usd: Mapped[float] = mapped_column(Float, default=0.0)
    line_total_bs: Mapped[float] = mapped_column(Float, default=0.0)

    order: Mapped[SaleOrder] = relationship("SaleOrder", back_populates="lines")
    product: Mapped[Product | None] = relationship("Product", back_populates="order_lines")


class SaleOrderPaymentMethod(Base):
    __tablename__ = "sale_order_payment_methods"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id: Mapped[str] = mapped_column(ForeignKey("sale_orders.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    method: Mapped[str] = mapped_column(String, default="not_specified")
    details: Mapped[str | None] = mapped_column(Text, nullable=True)

    order: Mapped[SaleOrder] = relationship("SaleOrder", back_populates="payment_methods")
