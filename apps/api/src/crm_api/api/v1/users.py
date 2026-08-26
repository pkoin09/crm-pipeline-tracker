"""Users/Clients API router."""

from fastapi import APIRouter, Depends, HTTPException, Query
from duckdb import DuckDBPyConnection
from typing import Optional, List

from crm_api.core.database import get_db
from crm_api.core.exceptions import NotFoundError, DisambiguationError
from crm_api.schemas.users import (
    ClientCreate,
    ClientUpdate,
    ClientResponse,
    ClientListParams,
    ClientListResponse,
    ClientSearchResult,
)
from crm_api.services.users import UserService
from crm_api.services.events import EventService

router = APIRouter(prefix="/users", tags=["Users"])


def get_user_service(db=Depends(get_db)) -> UserService:
    return UserService(db)


def get_event_service() -> EventService:
    return EventService()


@router.get("", response_model=ClientListResponse)
def list_users(
    params: ClientListParams = Depends(),
    service: UserService = Depends(get_user_service),
):
    """List users/clients with search and pagination."""
    users, total = service.list_users(
        page=params.page,
        page_size=params.page_size,
        search=params.search,
    )
    return ClientListResponse.create(
        items=[ClientResponse.model_validate(u) for u in users],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/search", response_model=List[ClientSearchResult])
def search_users(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=10, ge=1, le=50),
    service: UserService = Depends(get_user_service),
):
    """Search users by name (for autocomplete)."""
    return service.search_users(q, limit)


@router.post("", response_model=ClientResponse, status_code=201)
def create_user(
    user: ClientCreate,
    service: UserService = Depends(get_user_service),
    event_service: EventService = Depends(get_event_service),
):
    """Create a new client."""
    created = service.create_user(
        name=user.name,
        city=user.city,
        state=user.state,
        country=user.country,
        address=user.address,
        postal_code=user.postal_code,
        email=user.email,
        phone=user.phone,
        contact=user.contact,
    )
    event_service.log_event(
        job_id=0,
        kind="user_created",
        notes=f"Created client '{created.name}'",
    )
    return ClientResponse.model_validate(created)


@router.get("/{user_id}", response_model=ClientResponse)
def get_user(
    user_id: int,
    service: UserService = Depends(get_user_service),
):
    """Get a single client by ID."""
    user = service.get_user(user_id)
    if not user:
        raise NotFoundError("Client", user_id)
    return ClientResponse.model_validate(user)


@router.patch("/{user_id}", response_model=ClientResponse)
def update_user(
    user_id: int,
    user_update: ClientUpdate,
    service: UserService = Depends(get_user_service),
    event_service: EventService = Depends(get_event_service),
):
    """Update a client."""
    existing = service.get_user(user_id)
    if not existing:
        raise NotFoundError("Client", user_id)

    updated = service.update_user(user_id, **user_update.model_dump(exclude_unset=True))
    if not updated:
        raise NotFoundError("Client", user_id)

    event_service.log_event(
        job_id=0,
        kind="user_updated",
        notes=f"Updated client '{updated.name}'",
    )
    return ClientResponse.model_validate(updated)