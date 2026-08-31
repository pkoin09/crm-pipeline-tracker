from datetime import datetime

from crm_core.db import get_db
from crm_core.services import invoices
from crm_core.services.jobs import add_job


def job(name):
    return add_job(name, "Project", "", "$1,200")[0]


def set_day(monkeypatch, day):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 8, day)
    monkeypatch.setattr(invoices, "datetime", Clock)


def test_daily_numbers_span_jobs_and_stay_fixed_after_payment(monkeypatch):
    set_day(monkeypatch, 30)
    first = invoices.create_invoice(job("Acme"), "1200", installments=3)
    second = invoices.create_invoice(job("Beta"), "400")
    assert first["invoice_number"] == "INV-260830-001"
    assert second["invoice_number"] == "INV-260830-002"
    assert len(first["schedule"]) == 3

    set_day(monkeypatch, 31)
    invoices.record_payment(first["job_id"], first["seq"], amount="100")
    refreshed = invoices.invoice_render_payload(first["job_id"], first["seq"])
    assert refreshed["invoice_number"] == first["invoice_number"]
    assert refreshed["balance"] == "1100.00"
    third = invoices.create_invoice(first["job_id"], "200")
    assert third["invoice_number"] == "INV-260831-001"
    assert first["invoice_number"] in invoices.InvoiceService().render_html(refreshed)


def test_existing_database_backfill_preserves_ledger(monkeypatch):
    set_day(monkeypatch, 31)
    first = invoices.create_invoice(job("Acme"), "1200", installments=3)
    invoices.record_payment(first["job_id"], first["seq"], amount="100")
    conn = get_db()
    conn.execute("DROP TABLE invoice_numbers")  # simulate the previous schema
    conn.close()

    refreshed = invoices.invoice_render_payload(first["job_id"], first["seq"])
    assert refreshed["invoice_number"] == "INV-260831-001"
    assert len(refreshed["schedule"]) == 3
    assert refreshed["balance"] == "1100.00"
    assert len(refreshed["payments"]) == 1
    assert invoices.invoice_render_payload(first["job_id"], first["seq"]) == refreshed


def test_deleted_invoice_number_is_not_reused(monkeypatch):
    set_day(monkeypatch, 31)
    first = invoices.create_invoice(job("Acme"), "100")
    conn = get_db()
    conn.execute("DELETE FROM invoice_schedule")
    conn.execute("DELETE FROM invoices")
    conn.close()
    replacement = invoices.create_invoice(first["job_id"], "100")
    assert replacement["invoice_number"] == "INV-260831-002"
    assert replacement["seq"] == 2
