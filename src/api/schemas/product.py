from pydantic import BaseModel, Field, ConfigDict


class ProductBase(BaseModel):
    name: str
    unit_price: float = 0.0
    stock: int = 0
    included_taxes: list[int] = Field(default_factory=list)


class ProductCreate(ProductBase):
    id: str | None = None


class ProductUpdate(BaseModel):
    name: str | None = None
    unit_price: float | None = None
    stock: int | None = None
    included_taxes: list[int] | None = None


class ProductRead(ProductBase):
    id: str
    has_embedding: bool = False
    model_config = ConfigDict(from_attributes=True)


class ProductEmbedRequest(BaseModel):
    product_id: str | None = None
    force: bool = False  # If True, re-embed even if vector already exists


class ProductEmbedResponse(BaseModel):
    total_processed: int
    message: str
    updated_product_ids: list[str] = Field(default_factory=list)
