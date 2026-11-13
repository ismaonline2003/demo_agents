from typing import Literal
from pydantic import BaseModel, ConfigDict


class UserBase(BaseModel):
    email: str
    username: str | None = None
    role: Literal["admin", "client"] = "client"
    is_active: bool = True


class UserCreate(UserBase):
    id: str | None = None
    password: str


class UserUpdate(BaseModel):
    email: str | None = None
    username: str | None = None
    password: str | None = None
    role: Literal["admin", "client"] | None = None
    is_active: bool | None = None


class UserRead(UserBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    login: str  # Can be username or email
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
