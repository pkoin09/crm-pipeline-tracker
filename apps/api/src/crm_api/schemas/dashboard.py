"""Dashboard schemas for the API."""

from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict
from crm_api.schemas.jobs import PipelineCounts


class DashboardStats(BaseModel):
    active_jobs: int
    proposed_jobs: int
    completed_jobs: int
    paid_jobs: int
    overdue_invoices: int
    revenue_mtd: str
    revenue_ytd: str


class RevenuePoint(BaseModel):
    month: str
    revenue: str
    invoice_count: int


class OverdueInvoice(BaseModel):
    job_id: int
    seq: int
    client: str
    client_city: Optional[str] = None
    title: str
    total: str
    balance: str
    due_date: date
    days_overdue: int
    aging_bucket: str


class FollowUpJob(BaseModel):
    job_id: int
    client: str
    client_city: Optional[str] = None
    title: str
    status: str
    follow_up_date: date
    days_until_due: int


class ActivityEvent(BaseModel):
    id: int
    job_id: int
    job_title: str
    client: str
    client_city: Optional[str] = None
    kind: str
    doc_path: Optional[str] = None
    occurred_at: datetime
    notes: Optional[str] = None


class DashboardResponse(BaseModel):
    stats: DashboardStats
    pipeline: PipelineCounts
    revenue: List[RevenuePoint]
    overdue: List[OverdueInvoice]
    followups: List[FollowUpJob]
    activity: List[ActivityEvent]


class RevenueQueryParams(BaseModel):
    months: int = 12