"""Dashboard service wrapper for API."""

from typing import List, Dict, Any
from datetime import date

from crm_core.services.dashboard import DashboardService as CoreDashboardService
from crm_core.services.jobs import JobService as CoreJobService
from crm_core.services.invoices import InvoiceService as CoreInvoiceService
from crm_core.services.events import EventService as CoreEventService
from crm_core.db import get_db


class DashboardService:
    def __init__(self):
        # Don't create connection here - create it per-request like JobService
        pass

    def _get_core_service(self):
        db = get_db()
        return CoreDashboardService(db)

    def get_dashboard(self) -> Dict[str, Any]:
        return self._get_core_service().get_dashboard()

    def get_revenue(self, months: int = 12) -> List[Dict[str, Any]]:
        return self._get_core_service().get_revenue(months)