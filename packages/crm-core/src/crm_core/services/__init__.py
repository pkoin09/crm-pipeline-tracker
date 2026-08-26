"""Business-logic services."""

from crm_core.services.jobs import JobService
from crm_core.services.invoices import InvoiceService
from crm_core.services.events import EventService
from crm_core.services.meetings import MeetingService
from crm_core.services.documents import DocumentService
from crm_core.services.users import UserService, get_or_create_user
from crm_core.services.dashboard import DashboardService

__all__ = [
    "JobService",
    "InvoiceService",
    "EventService",
    "MeetingService",
    "DocumentService",
    "UserService",
    "DashboardService",
    "get_or_create_user",
]