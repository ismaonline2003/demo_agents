from typing import Literal
from pydantic import BaseModel, Field


class ClientInfo(BaseModel):
    id: str | None = Field(default=None, description="The unique identifier of the contact person")
    name: str | None = Field(default=None, description="The name of the contact person")
    phone: str | None = Field(default=None, description="The phone number of the contact person")
    address: str | None = Field(default=None, description="The address of the contact person")
    rif_ci: str | None = Field(default=None, description="The CI (identification number) of the contact person")
    email: str | None = Field(default=None, description="The email of the contact person")
    google_maps_link: str | None = Field(default=None, description="The Google Maps link of the address provided by the contact person")
    city: str | None = Field(default=None, description="The city of the contact person")
    country: str | None = Field(default=None, description="The country of the contact person")


class ProductInfo(BaseModel):
    id: str | None = Field(default=None, description="The unique identifier of the product")
    name: str = Field(description="The name of the product")
    unit_price: float = Field(default=0.0, description="The price of the product")
    included_taxes: list[int] = Field(default_factory=list, description="taxes included in the product price, if any")


class PaymentMethodInfo(BaseModel):
    id: str | None = Field(default=None, description="The unique identifier of the payment method")
    name: str = Field(description="The name of the payment method")
    method: Literal["cash", "bank_transfer", "mobile_pay", "credit_card", "debit_card", "binance", "paypal", "other", "not_specified"] = Field(
        default="not_specified", description="The payment method selected by the customer"
    )
    details: str | None = Field(default=None, description="Additional details about the payment method, if any")


class DeliveryInfo(BaseModel):
    id: str | None = Field(default=None, description="The unique identifier of the delivery method")
    method: Literal["delivery", "pickup", "other", "not_specified"] = Field(
        default="not_specified", description="The delivery method selected by the customer"
    )
    address: str | None = Field(default=None, description="The address for delivery, if applicable")
    google_maps_link: str | None = Field(default=None, description="The Google Maps link of the delivery address, if applicable")


class CurrencyRateInfo(BaseModel):
    id: str | None = Field(default=None, description="The unique identifier of the currency exchange rate")
    rate: float | None = Field(default=None, description="The currency exchange rate at the time of the order")
    date: str | None = Field(default=None, description="The date of the currency exchange rate")


class SaleOrderLine(BaseModel):
    id: str | None = Field(default=None, description="The unique identifier of the sale order line")
    product: ProductInfo = Field(description="The product information")
    price_unit: float = Field(default=0.0, description="The unit price of the product")
    quantity: int = Field(default=1, description="The quantity of the product ordered")
    included_taxes: list[int] = Field(default_factory=list, description="List of taxes included in the product price, if any")
    discount: float = Field(default=0.0, description="The discount applied to the product, if any")
    line_amount_without_taxes_usd: float = Field(default=0.0, description="The total price for this line item without taxes (unit_price * quantity)")
    line_amount_without_taxes_bs: float = Field(default=0.0, description="The total price for this line item without taxes in Bs (if applicable)")
    line_total_usd: float = Field(default=0.0, description="The total price for this line item (unit_price * quantity)")
    line_total_bs: float = Field(default=0.0, description="The total price for this line item in Bs (if applicable)")


class SaleOrderGeneratorData(BaseModel):
    id: str | None = Field(default=None, description="The unique identifier of the sale order")
    order_date: str | None = Field(default=None, description="The date of the order")
    currency_rate: CurrencyRateInfo = Field(default_factory=CurrencyRateInfo, description="The currency exchange rate at the time of the order")
    state: Literal["draft", "confirmed", "cancelled"] = Field(default="draft", description="The sale order state of the conversation")
    client_data: ClientInfo = Field(default_factory=ClientInfo, description="The data of the client")
    lines: list[SaleOrderLine] = Field(default_factory=list, description="List of sale order lines with the products and their details")
    payment_methods: list[PaymentMethodInfo] = Field(default_factory=list, description="The payment method selected by the customer")
    delivery_info: DeliveryInfo = Field(default_factory=DeliveryInfo, description="The delivery information for the order")
    observations: str | None = Field(default=None, description="Any additional observations or notes about the order")
    order_amount_without_taxes_usd: float = Field(default=0.0, description="The total amount of the order without taxes in USD")
    order_amount_without_taxes_bs: float = Field(default=0.0, description="The total amount of the order without taxes in Bs (if applicable)")
    order_amount_with_taxes_usd: float = Field(default=0.0, description="The total amount of the order with taxes in USD")
    order_amount_with_taxes_bs: float = Field(default=0.0, description="The total amount of the order with taxes in Bs (if applicable)")
