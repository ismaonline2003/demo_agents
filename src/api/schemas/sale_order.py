from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

from api.schemas.client import ClientCreate, ClientRead
from api.schemas.product import ProductCreate, ProductRead


class PaymentMethodSchema(BaseModel):
    id: str | None = None
    name: str
    method: Literal["cash", "bank_transfer", "mobile_pay", "credit_card", "debit_card", "binance", "paypal", "other", "not_specified"] = "not_specified"
    details: str | None = None
    model_config = ConfigDict(from_attributes=True)


class SaleOrderLineCreate(BaseModel):
    id: str | None = None
    product_id: str | None = None
    product: ProductCreate | None = None
    price_unit: float = 0.0
    quantity: int = 1
    included_taxes: list[int] = Field(default_factory=list)
    discount: float = 0.0


class SaleOrderLineRead(BaseModel):
    id: str
    order_id: str
    product_id: str | None = None
    product: ProductRead | None = None
    price_unit: float
    quantity: int
    included_taxes: list[int] = Field(default_factory=list)
    discount: float
    line_amount_without_taxes_usd: float
    line_amount_without_taxes_bs: float
    line_total_usd: float
    line_total_bs: float
    model_config = ConfigDict(from_attributes=True)


class SaleOrderCreate(BaseModel):
    id: str | None = None
    order_date: str | None = None
    state: Literal["draft", "confirmed", "cancelled"] = "draft"
    client_id: str | None = None
    client_data: ClientCreate | None = None

    currency_rate_id: str | None = None
    currency_rate: float | None = None
    currency_rate_date: str | None = None

    delivery_id: str | None = None
    delivery_method: Literal["delivery", "pickup", "other", "not_specified"] = "not_specified"
    delivery_address: str | None = None
    delivery_google_maps_link: str | None = None

    observations: str | None = None

    lines: list[SaleOrderLineCreate] = Field(default_factory=list)
    payment_methods: list[PaymentMethodSchema] = Field(default_factory=list)


class SaleOrderUpdate(BaseModel):
    order_date: str | None = None
    state: Literal["draft", "confirmed", "cancelled"] | None = None
    client_id: str | None = None

    currency_rate_id: str | None = None
    currency_rate: float | None = None
    currency_rate_date: str | None = None

    delivery_id: str | None = None
    delivery_method: Literal["delivery", "pickup", "other", "not_specified"] | None = None
    delivery_address: str | None = None
    delivery_google_maps_link: str | None = None

    observations: str | None = None

    lines: list[SaleOrderLineCreate] | None = None
    payment_methods: list[PaymentMethodSchema] | None = None


class SaleOrderRead(BaseModel):
    id: str
    order_date: str | None = None
    state: str
    client_id: str | None = None
    client: ClientRead | None = None

    currency_rate_id: str | None = None
    currency_rate: float | None = None
    currency_rate_date: str | None = None

    delivery_id: str | None = None
    delivery_method: str
    delivery_address: str | None = None
    delivery_google_maps_link: str | None = None

    observations: str | None = None
    order_amount_without_taxes_usd: float
    order_amount_without_taxes_bs: float
    order_amount_with_taxes_usd: float
    order_amount_with_taxes_bs: float

    lines: list[SaleOrderLineRead] = Field(default_factory=list)
    payment_methods: list[PaymentMethodSchema] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
