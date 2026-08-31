"""Invoice schemas for the API."""

from datetime import date
from typing import Optional, Literal
from pydantic import BaseModel, Field, ConfigDict
from crm_api.schemas.common import ListParams, PaginatedResponse


class InvoiceScheduleLine(BaseModel):
    line: int
    due_date: date
    amount: str


class InvoicePayment(BaseModel):
    id: int
    line: Optional[int] = None
    amount: str
    paid_date: date
    notes: Optional[str] = None


class InvoiceBase(BaseModel):
    amount: str = Field(..., min_length=1)
    installments: int = Field(default=1, ge=1, le=12)
    every: Literal["month", "week", "days"] = "month"
    first_due: Optional[date] = None
    anchor_day: Optional[int] = Field(default=None, ge=1, le=31)
    memo: Optional[str] = None


class InvoiceCreate(InvoiceBase):
    pass


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: int
    seq: int
    invoice_number: str
    client: str
    title: str
    doc_date: date
    memo: Optional[str] = None
    folder_path: str
    schedule: list[InvoiceScheduleLine]
    payments: list[InvoicePayment]
    status: str
    total: str
    balance: str
    user: Optional[dict] = None


class InvoiceListParams(ListParams):
    status: Optional[Literal["SENT", "PAID", "PARTIAL", "OVERDUE"]] = None


class InvoiceListResponse(PaginatedResponse[InvoiceResponse]):
    pass


class PaymentCreate(BaseModel):
    line: Optional[int] = Field(default=None, ge=1)
    amount: Optional[str] = None
    paid_date: Optional[date] = None
    notes: Optional[str] = None


class PaymentResponse(BaseModel):
    job_id: int
    seq: int
    line: Optional[int] = None
    amount: str
    paid_date: date
    already_paid: bool