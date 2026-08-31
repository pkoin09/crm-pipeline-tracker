"""Job schemas for the API."""

from datetime import date
from decimal import Decimal
from typing import Optional, Literal, Set
from pydantic import BaseModel, Field, ConfigDict
from crm_api.schemas.common import ListParams, PaginatedResponse


class JobBase(BaseModel):
    client: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    url: str = ""
    pay: str = ""
    city: Optional[str] = None


class JobCreate(JobBase):
    model_config = ConfigDict(extra="forbid")
    client: str = ""
    user_id: Optional[int] = Field(default=None, gt=0)


class JobUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: Optional[int] = Field(default=None, gt=0)
    client: Optional[str] = Field(default=None, min_length=1)
    title: Optional[str] = Field(default=None, min_length=1)
    url: Optional[str] = None
    pay: Optional[str] = None
    city: Optional[str] = None
    status: Optional[str] = None


class JobResponse(JobBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    applied_date: date
    follow_up_date: Optional[date] = None
    proposed_date: Optional[date] = None
    contract_date: Optional[date] = None
    invoice_date: Optional[date] = None
    paid_date: Optional[date] = None
    user_id: Optional[int] = None
    folder_path: str


class JobListParams(ListParams):
    status: Optional[str] = None


class JobListResponse(PaginatedResponse[JobResponse]):
    pass


class PipelineCounts(BaseModel):
    APPLIED: int = 0
    PROPOSED: int = 0
    ACCEPTED: int = 0
    ACTIVE: int = 0
    COMPLETED: int = 0
    INVOICED: int = 0
    PAID: int = 0
    DENIED: int = 0


class JobStatus(str):
    APPLIED = "APPLIED"
    PROPOSED = "PROPOSED"
    ACCEPTED = "ACCEPTED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    INVOICED = "INVOICED"
    PAID = "PAID"
    DENIED = "DENIED"


# Allowed status transitions
ALLOWED_TRANSITIONS: dict[str, Set[str]] = {
    "APPLIED": {"PROPOSED", "DENIED"},
    "PROPOSED": {"ACCEPTED", "DENIED"},
    "ACCEPTED": {"ACTIVE", "COMPLETED", "INVOICED", "DENIED"},
    "ACTIVE": {"COMPLETED", "DENIED", "PAID"},
    "COMPLETED": {"INVOICED", "PAID", "DENIED"},
    "INVOICED": {"PAID", "DENIED"},
    "PAID": set(),
    "DENIED": set(),
}


class JobStatusTransition(BaseModel):
    status: str = Field(..., pattern="^(APPLIED|PROPOSED|ACCEPTED|ACTIVE|COMPLETED|INVOICED|PAID|DENIED)$")