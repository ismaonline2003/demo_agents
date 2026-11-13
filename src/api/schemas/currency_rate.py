from pydantic import BaseModel, ConfigDict


class CurrencyRateBase(BaseModel):
    rate: float = 1.0
    date: str | None = None


class CurrencyRateCreate(CurrencyRateBase):
    id: str | None = None


class CurrencyRateUpdate(BaseModel):
    rate: float | None = None
    date: str | None = None


class CurrencyRateRead(CurrencyRateBase):
    id: str
    model_config = ConfigDict(from_attributes=True)
