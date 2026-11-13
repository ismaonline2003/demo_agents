from pydantic import BaseModel, ConfigDict


class ClientBase(BaseModel):
    name: str | None = None
    phone: str | None = None
    address: str | None = None
    rif_ci: str | None = None
    email: str | None = None
    google_maps_link: str | None = None
    city: str | None = None
    country: str | None = None


class ClientCreate(ClientBase):
    id: str | None = None


class ClientUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    address: str | None = None
    rif_ci: str | None = None
    email: str | None = None
    google_maps_link: str | None = None
    city: str | None = None
    country: str | None = None


class ClientRead(ClientBase):
    id: str
    model_config = ConfigDict(from_attributes=True)
