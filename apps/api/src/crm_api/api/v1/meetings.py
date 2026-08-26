"""Meetings API router."""

from fastapi import APIRouter, Depends, HTTPException
from duckdb import DuckDBPyConnection
from typing import Optional

from crm_api.core.database import get_db
from crm_api.core.exceptions import NotFoundError
from crm_api.schemas.meetings import (
    MeetingCreate,
    MeetingUpdate,
    MeetingResponse,
    MeetingListParams,
    MeetingListResponse,
)
from crm_api.services.meetings import MeetingService
from crm_api.services.events import EventService
from crm_api.services.jobs import JobService as CoreJobService

router = APIRouter(prefix="/jobs/{job_id}/meetings", tags=["Meetings"])


def get_meeting_service() -> MeetingService:
    return MeetingService()


def get_event_service() -> EventService:
    return EventService()


def get_job_service() -> CoreJobService:
    return CoreJobService()


# Global meetings list endpoint
global_meetings_router = APIRouter(prefix="/meetings", tags=["Meetings"])


@global_meetings_router.get("", response_model=MeetingListResponse)
def list_meetings(
    params: MeetingListParams = Depends(),
    service: MeetingService = Depends(get_meeting_service),
):
    """List meetings with filtering and pagination."""
    meetings, total = service.list_meetings(
        page=params.page,
        page_size=params.page_size,
        job_id=params.job_id,
    )
    return MeetingListResponse.create(
        items=[MeetingResponse.model_validate(m) for m in meetings],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=MeetingResponse, status_code=201)
def create_meeting(
    job_id: int,
    meeting: MeetingCreate,
    meeting_service: MeetingService = Depends(get_meeting_service),
    job_service: CoreJobService = Depends(get_job_service),
    event_service: EventService = Depends(get_event_service),
):
    """Create a new meeting for a job."""
    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    created = meeting_service.create_meeting(
        job_id=job_id,
        meeting_date=meeting.meeting_date,
        meeting_time=meeting.meeting_time,
        title=meeting.title,
        notes=meeting.notes,
        description=meeting.description,
    )
    event_service.log_event(
        job_id=job_id,
        kind="meeting_scheduled",
        notes=f"Meeting scheduled: {created.title} on {created.meeting_date}",
    )
    return MeetingResponse.model_validate(created)


@router.get("/{meeting_id}", response_model=MeetingResponse)
def get_meeting(
    job_id: int,
    meeting_id: int,
    meeting_service: MeetingService = Depends(get_meeting_service),
):
    """Get a single meeting by ID."""
    meeting = meeting_service.get_meeting(meeting_id)
    if not meeting or meeting.job_id != job_id:
        raise NotFoundError("Meeting", meeting_id)
    return MeetingResponse.model_validate(meeting)


@router.patch("/{meeting_id}", response_model=MeetingResponse)
def update_meeting(
    job_id: int,
    meeting_id: int,
    meeting_update: MeetingUpdate,
    meeting_service: MeetingService = Depends(get_meeting_service),
    event_service: EventService = Depends(get_event_service),
):
    """Update a meeting."""
    meeting = meeting_service.get_meeting(meeting_id)
    if not meeting or meeting.job_id != job_id:
        raise NotFoundError("Meeting", meeting_id)

    updated = meeting_service.update_meeting(meeting_id, **meeting_update.model_dump(exclude_unset=True))
    if not updated:
        raise NotFoundError("Meeting", meeting_id)

    event_service.log_event(
        job_id=job_id,
        kind="meeting_updated",
        notes=f"Meeting updated: {updated.title}",
    )
    return MeetingResponse.model_validate(updated)


@router.delete("/{meeting_id}", status_code=204)
def delete_meeting(
    job_id: int,
    meeting_id: int,
    meeting_service: MeetingService = Depends(get_meeting_service),
    event_service: EventService = Depends(get_event_service),
):
    """Delete a meeting."""
    meeting = meeting_service.get_meeting(meeting_id)
    if not meeting or meeting.job_id != job_id:
        raise NotFoundError("Meeting", meeting_id)

    meeting_service.delete_meeting(meeting_id)
    event_service.log_event(
        job_id=job_id,
        kind="meeting_deleted",
        notes=f"Meeting deleted: {meeting.title}",
    )
    return None