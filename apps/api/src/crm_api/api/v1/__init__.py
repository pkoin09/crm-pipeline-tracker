"""API v1 router exports."""

from crm_api.api.v1 import jobs as jobs_module
from crm_api.api.v1 import invoices as invoices_module
from crm_api.api.v1 import users as users_module
from crm_api.api.v1 import meetings as meetings_module
from crm_api.api.v1 import events as events_module
from crm_api.api.v1 import documents as documents_module
from crm_api.api.v1 import dashboard as dashboard_module

jobs = jobs_module
invoices = invoices_module
users = users_module
meetings = meetings_module
events = events_module
documents = documents_module
dashboard = dashboard_module

__all__ = [
    "jobs",
    "invoices",
    "users",
    "meetings",
    "events",
    "documents",
    "dashboard",
]