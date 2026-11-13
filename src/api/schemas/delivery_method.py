from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class DeliveryMethodBase(BaseModel):
    method: Literal["delivery", "pickup", "other", "not_specified"] = "not_specified"
    address: str | None = None
    google_maps_link: str | None = None


class DeliveryMethodCreate(DeliveryMethodBase):
    id: str | None = None


class DeliveryMethodUpdate(BaseModel):
    method: Literal["delivery", "pickup", "other", "not_specified"] | None = None
    address: str | None = None
    google_maps_link: str | None = None


class DeliveryMethodRead(DeliveryMethodBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class DeliveryMethodEmbedRequest(BaseModel):
    delivery_method_id: str | None = None
    force: bool = False


class DeliveryMethodEmbedResponse(BaseModel):
    total_processed: int
    message: str
    updated_delivery_method_ids: list[str] = Field(default_factory=list)
