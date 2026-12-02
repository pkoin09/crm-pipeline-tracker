"""Dashboard API router."""

from fastapi import APIRouter, Depends, Query
from duckdb import DuckDBPyConnection
from typing import Optional, List
from datetime import date

from crm_api.core.database import get_db
from crm_api.schemas.dashboard import (
    DashboardResponse,
    RevenueQueryParams,
)
from crm_api.services.dashboard import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def get_dashboard_service() -> DashboardService:
    return DashboardService()


@router.get("", response_model=DashboardResponse)
def get_dashboard(
    service: DashboardService = Depends(get_dashboard_service),
):
    """Get full dashboard data."""
    return service.get_dashboard()


@router.get("/revenue", response_model=List[dict])
def get_revenue(
    months: int = Query(default=12, ge=1, le=60),
    service: DashboardService = Depends(get_dashboard_service),
):
    """Get revenue data for charts."""
    return service.get_revenue(months)