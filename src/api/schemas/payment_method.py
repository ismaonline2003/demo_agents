from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class PaymentMethodBase(BaseModel):
    name: str
    method: Literal["cash", "bank_transfer", "mobile_pay", "credit_card", "debit_card", "binance", "paypal", "other", "not_specified"] = "not_specified"
    details: str | None = None


class PaymentMethodCreate(PaymentMethodBase):
    id: str | None = None


class PaymentMethodUpdate(BaseModel):
    name: str | None = None
    method: Literal["cash", "bank_transfer", "mobile_pay", "credit_card", "debit_card", "binance", "paypal", "other", "not_specified"] | None = None
    details: str | None = None


class PaymentMethodRead(PaymentMethodBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class PaymentMethodEmbedRequest(BaseModel):
    payment_method_id: str | None = None
    force: bool = False


class PaymentMethodEmbedResponse(BaseModel):
    total_processed: int
    message: str
    updated_payment_method_ids: list[str] = Field(default_factory=list)
