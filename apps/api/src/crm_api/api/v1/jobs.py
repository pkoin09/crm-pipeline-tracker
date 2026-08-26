"""Jobs API router."""

from fastapi import APIRouter, Depends, HTTPException, Query
from duckdb import DuckDBPyConnection
from typing import Optional
from datetime import date

from crm_api.core.database import get_db
from crm_api.core.exceptions import NotFoundError, InvalidTransitionError
from crm_api.schemas.jobs import (
    JobCreate,
    JobUpdate,
    JobResponse,
    JobListParams,
    JobListResponse,
    PipelineCounts,
    JobStatusTransition,
    ALLOWED_TRANSITIONS,
)
from crm_api.services.jobs import JobService
from crm_api.services.events import EventService
from crm_core.models import JobStatus

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def get_job_service() -> JobService:
    return JobService()


def get_event_service() -> EventService:
    return EventService()


@router.get("", response_model=JobListResponse)
def list_jobs(
    params: JobListParams = Depends(),
    service: JobService = Depends(get_job_service),
):
    """List jobs with filtering, search, and pagination."""
    jobs, total = service.list_jobs(
        page=params.page,
        page_size=params.page_size,
        status=params.status,
        search=params.search,
        sort_by=params.sort_by,
        sort_desc=params.sort_desc,
    )
    return JobListResponse.create(
        items=[JobResponse.model_validate(j) for j in jobs],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=JobResponse, status_code=201)
def create_job(
    job: JobCreate,
    service: JobService = Depends(get_job_service),
    event_service: EventService = Depends(get_event_service),
):
    """Create a new job."""
    created = service.create_job(
        client=job.client,
        title=job.title,
        url=job.url,
        pay=job.pay,
        city=job.city,
    )
    event_service.log_event(
        job_id=created.id,
        kind="job_created",
        notes=f"Created job '{created.title}' for client '{created.client}'",
    )
    return JobResponse.model_validate(created)


@router.get("/pipeline", response_model=PipelineCounts)
def get_pipeline(service: JobService = Depends(get_job_service)):
    """Get pipeline counts by status."""
    counts = service.get_pipeline_counts()
    return PipelineCounts(**counts)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    service: JobService = Depends(get_job_service),
):
    """Get a single job by ID."""
    job = service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)
    return JobResponse.model_validate(job)


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: int,
    job_update: JobUpdate,
    service: JobService = Depends(get_job_service),
    event_service: EventService = Depends(get_event_service),
):
    """Update a job."""
    # Check if job exists
    existing = service.get_job(job_id)
    if not existing:
        raise NotFoundError("Job", job_id)

    # Handle status transition separately
    update_data = job_update.model_dump(exclude_unset=True)
    status = update_data.pop("status", None)

    if status:
        # Validate transition
        current_status = existing.status
        allowed = ALLOWED_TRANSITIONS.get(current_status, set())
        if allowed and status not in allowed:
            raise InvalidTransitionError(current_status, status, list(allowed))

        updated = service.transition_job(job_id, status)
        event_service.log_event(
            job_id=job_id,
            kind="status_changed",
            notes=f"Status changed from {current_status} to {status}",
        )
    else:
        updated = service.update_job(job_id, **update_data)

    if not updated:
        raise NotFoundError("Job", job_id)
    return JobResponse.model_validate(updated)


@router.post("/{job_id}/status", response_model=JobResponse)
def transition_job_status(
    job_id: int,
    transition: JobStatusTransition,
    service: JobService = Depends(get_job_service),
    event_service: EventService = Depends(get_event_service),
):
    """Transition job to a new status."""
    existing = service.get_job(job_id)
    if not existing:
        raise NotFoundError("Job", job_id)

    current_status = existing.status
    requested = transition.status
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())

    if allowed and requested not in allowed:
        raise InvalidTransitionError(current_status, requested, list(allowed))

    updated = service.transition_job(job_id, requested)
    if not updated:
        raise NotFoundError("Job", job_id)

    event_service.log_event(
        job_id=job_id,
        kind="status_changed",
        notes=f"Status changed from {current_status} to {requested}",
    )
    return JobResponse.model_validate(updated)


@router.delete("/{job_id}", status_code=204)
def delete_job(
    job_id: int,
    service: JobService = Depends(get_job_service),
    event_service: EventService = Depends(get_event_service),
):
    """Soft delete a job (marks as DENIED)."""
    existing = service.get_job(job_id)
    if not existing:
        raise NotFoundError("Job", job_id)

    service.soft_delete_job(job_id)
    event_service.log_event(
        job_id=job_id,
        kind="job_deleted",
        notes=f"Job '{existing.title}' marked as DENIED",
    )
    return None