"""Derived OVERDUE status: a schedule line past its due_date with a short ledger.

OVERDUE is never stored — it's computed from the schedule + payments ledger (see
current-context.md invoice-ledger memo). This pins that contract so a future
change that re-introduces a stored `status` column is forced to justify itself.
"""

from datetime import date

from crm_core.services.invoices import _derived_status, create_invoice, list_invoices, record_payment
from crm_core.services.jobs import add_job


def _past_due_invoice(client="Acme"):
    """Create a job + an invoice whose single schedule line is already past due."""
    j = add_job(client, "Pipeline", "", "$800")[0]
    return j, create_invoice(j, "$800", first_due=date(2020, 1, 1))


def test_unpaid_past_due_derives_overdue():
    j, _ = _past_due_invoice()
    assert _derived_status(j, 1) == "OVERDUE"
    inv = [r for r in list_invoices() if r.job_id == j][0]
    assert inv.status == "OVERDUE"


def test_paying_overdue_clears_to_paid():
    j, _ = _past_due_invoice()
    record_payment(j, 1)  # pay the past-due line in full
    assert _derived_status(j, 1) == "PAID"


def test_future_due_unpaid_is_sent_not_overdue():
    """A not-yet-due unpaid invoice must not be flagged OVERDUE (only past-due counts)."""
    j = add_job("Gamma", "Site", "", "$800")[0]
    create_invoice(j, "$800", first_due=date(2099, 1, 1))  # far future
    assert _derived_status(j, 1) == "SENT"


def test_status_is_derived_not_stored():
    """No `status` column exists on the invoices table to flip — it's computed."""
    from crm_core.db import get_db

    conn = get_db()
    cols = {row[1] for row in conn.execute("PRAGMA table_info('invoices')").fetchall()}
    assert "status" not in cols
    assert "paid_date" not in cols
