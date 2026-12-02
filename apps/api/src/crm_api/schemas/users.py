"""User/Client schemas for the API."""

from datetime import date
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from crm_api.schemas.common import ListParams, PaginatedResponse


class ClientBase(BaseModel):
    name: str = Field(..., min_length=1)
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "USA"
    address: Optional[str] = None
    postal_code: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    contact: Optional[str] = None


class ClientCreate(ClientBase):
    model_config = ConfigDict(extra="forbid")


class ClientUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = Field(default=None, min_length=1)
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    address: Optional[str] = None
    postal_code: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    contact: Optional[str] = None


class ClientResponse(ClientBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: date


class ClientListParams(ListParams):
    pass


class ClientListResponse(PaginatedResponse[ClientResponse]):
    pass


class ClientSearchResult(BaseModel):
    id: int
    name: str
    city: Optional[str] = None
    email: Optional[str] = None