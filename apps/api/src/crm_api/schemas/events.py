"""Event schemas for the API."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from crm_api.schemas.common import ListParams, PaginatedResponse


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    kind: str
    doc_path: Optional[str] = None
    occurred_at: datetime
    notes: Optional[str] = None


class EventListParams(ListParams):
    job_id: int
    kind: Optional[str] = None


class EventListResponse(PaginatedResponse[EventResponse]):
    pass