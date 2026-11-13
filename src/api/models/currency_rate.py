import uuid
from sqlalchemy import String, Float
from sqlalchemy.orm import Mapped, mapped_column

from api.models.base import Base


class CurrencyRate(Base):
    __tablename__ = "currency_rates"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    date: Mapped[str | None] = mapped_column(String, nullable=True)
