"""Two clients with the same name stay distinguishable on the dashboard (by city)."""

from crm_core.services.dashboard import DashboardService
from crm_core.services.invoices import create_invoice
from crm_core.services.jobs import add_job


def test_dashboard_activity_carries_client_city_for_same_name_clients():
    a = add_job("Alex Morgan", "Bakery website", city="Austin")[0]
    b = add_job("Alex Morgan", "Studio booking app", city="Denver")[0]
    create_invoice(a, "$1,200")
    create_invoice(b, "$1,200", installments=3)

    activity = DashboardService().get_recent_activity()
    cities = {e["job_id"]: e["client_city"] for e in activity}
    assert cities[a] == "Austin"
    assert cities[b] == "Denver"
    assert all(e["client"] == "Alex Morgan" for e in activity)
