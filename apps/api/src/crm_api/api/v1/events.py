"""Events API router."""

from fastapi import APIRouter, Depends, HTTPException
from duckdb import DuckDBPyConnection
from typing import Optional

from crm_api.core.database import get_db
from crm_api.core.exceptions import NotFoundError
from crm_api.schemas.events import (
    EventResponse,
    EventListParams,
    EventListResponse,
)
from crm_api.services.events import EventService
from crm_api.services.jobs import JobService as CoreJobService

router = APIRouter(prefix="/events/jobs/{job_id}", tags=["Events"])


def get_event_service() -> EventService:
    return EventService()


def get_job_service() -> CoreJobService:
    return CoreJobService()


@router.get("", response_model=EventListResponse)
def list_events(
    job_id: int,
    params: EventListParams = Depends(),
    event_service: EventService = Depends(get_event_service),
    job_service: CoreJobService = Depends(get_job_service),
):
    """List events for a job with filtering and pagination."""
    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    events, total = event_service.list_events(
        job_id=job_id,
        page=params.page,
        page_size=params.page_size,
        kind=params.kind,
    )
    return EventListResponse.create(
        items=[EventResponse.model_validate(e) for e in events],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )