"""Dashboard totals follow invoice ledger and calendar months."""
from datetime import date, timedelta
from crm_core.services.dashboard import DashboardService
from crm_core.services.jobs import add_job
from crm_core.services.invoices import create_invoice, record_payment


def test_revenue_counts_documents_not_installment_payments(db):
    job_id, _ = add_job('Revenue client', 'Monthly job')
    create_invoice(job_id, '120', installments=2)
    record_payment(job_id, 1, amount='20')
    record_payment(job_id, 1, amount='40')
    service = DashboardService(db)
    revenue = service.get_revenue(12)
    assert len({point['month'] for point in revenue}) == 12
    assert revenue[-1]['month'] == date.today().strftime('%Y-%m')
    assert revenue[-1]['revenue'] == '60.00'
    assert revenue[-1]['invoice_count'] == 1
    assert service.get_stats()['revenue_mtd'] == '60.00'


def test_overdue_after_partial_payment(db):
    job_id, _ = add_job('Overdue client', 'Overdue job')
    create_invoice(job_id, '120', first_due=date.today() - timedelta(days=5))
    record_payment(job_id, 1, amount='20')
    overdue = DashboardService(db).get_overdue()
    assert overdue[0]['balance'] == '100.00'
    assert overdue[0]['days_overdue'] == 5
