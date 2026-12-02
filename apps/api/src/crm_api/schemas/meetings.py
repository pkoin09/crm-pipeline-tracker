"""Meeting schemas for the API."""

from datetime import date, time
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from crm_api.schemas.common import ListParams, PaginatedResponse


class MeetingBase(BaseModel):
    meeting_date: date
    meeting_time: time
    title: str = Field(..., min_length=1)
    notes: Optional[str] = None
    description: Optional[str] = None


class MeetingCreate(MeetingBase):
    pass


class MeetingUpdate(BaseModel):
    meeting_date: Optional[date] = None
    meeting_time: Optional[time] = None
    title: Optional[str] = Field(default=None, min_length=1)
    notes: Optional[str] = None
    description: Optional[str] = None


class MeetingResponse(MeetingBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int


class MeetingListParams(ListParams):
    job_id: Optional[int] = None


class MeetingListResponse(PaginatedResponse[MeetingResponse]):
    pass