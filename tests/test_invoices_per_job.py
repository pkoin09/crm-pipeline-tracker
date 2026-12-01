"""Per-job invoice docs + the schedule/ledger model (schema v3).

Covers the v3 invoice design (docs/design-notes.md): an invoice is a single living
document per (job_id, seq), with a schedule of due rows and a payments ledger.
Status (SENT/PAID/PARTIAL/OVERDUE) is derived from the two, never stored — so
there is no "got paid but forgot to flip the status" failure mode.
"""

from crm_core.services.invoices import (
    create_invoice,
    get_payments,
    job_is_fully_paid,
    list_invoices,
    record_payment,
)
from crm_core.services.jobs import add_job


def _make_job(client="Acme", title="Pipeline"):
    return add_job(client, title, "", "$1,200")[0]


def test_each_job_starts_at_doc_seq_1():
    """Two jobs each get their own doc seq 1 — no cross-job collision after a database reset."""
    j1 = _make_job("Acme")
    j2 = _make_job("Beta")
    r1 = create_invoice(j1, "$1,200")
    r2 = create_invoice(j2, "$800")
    assert r1["seq"] == 1
    assert r2["seq"] == 1
    assert r1["job_id"] == j1
    assert r2["job_id"] == j2


def test_multiple_invoices_for_one_job_increment_doc_seq():
    """A second invoice doc for the SAME job is doc seq 2; a different job still starts at 1."""
    j1 = _make_job("Acme")
    j2 = _make_job("Beta")
    assert create_invoice(j1, "$1,200")["seq"] == 1
    assert create_invoice(j1, "$600")["seq"] == 2
    assert create_invoice(j2, "$800")["seq"] == 1  # job 2 independent


def test_installments_split_into_schedule_lines():
    """`--installments 3` yields 3 schedule rows that sum exactly to the total."""
    j = _make_job("Acme")
    res = create_invoice(j, "$1,200", installments=3)
    assert len(res["schedule"]) == 3
    amounts = [float(s["amount"]) for s in res["schedule"]]
    assert sum(amounts) == 1200.0
    assert all(a == 400.0 for a in amounts)  # even split


def test_pay_one_installment_does_not_fully_pay_job():
    """Paying one schedule line leaves the job not fully paid while others are unpaid."""
    j = _make_job("Acme")
    create_invoice(j, "$1,200", installments=3)  # 3 lines of $400

    assert record_payment(j, 1) is not None  # auto-pays line 1 in full
    assert job_is_fully_paid(j) is False  # lines 2, 3 still unpaid

    assert record_payment(j, 1) is not None  # line 2
    assert record_payment(j, 1) is not None  # line 3
    assert job_is_fully_paid(j) is True


def test_record_payment_missing_invoice_returns_none():
    """A non-existent invoice returns None, not a silent success."""
    j = _make_job("Acme")
    create_invoice(j, "$1,200")  # doc seq 1 exists
    assert record_payment(j, 99) is None      # wrong doc seq
    assert record_payment(999, 1) is None      # wrong job


def test_partial_payment_keeps_balance():
    """A partial payment covers part of a line; the job isn't fully paid."""
    j = _make_job("Acme")
    create_invoice(j, "$1,200")
    res = record_payment(j, 1, amount="600")  # half of the line
    assert res is not None
    assert job_is_fully_paid(j) is False
    pays = get_payments(j, 1)
    assert float(pays[0][2]) == 600.0


def test_refund_is_negative_ledger_row():
    """A negative payment (refund) reduces the paid balance — storage exists, no command UI yet."""
    j = _make_job("Acme")
    create_invoice(j, "$1,200")
    record_payment(j, 1)            # pay in full -> fully paid
    assert job_is_fully_paid(j) is True
    record_payment(j, 1, amount="-200")  # refund: negative ledger row, no line
    assert job_is_fully_paid(j) is False  # balance reopened


def test_list_invoices_shows_derived_status():
    j = _make_job("Acme")
    create_invoice(j, "$1,200", installments=2)
    rows = list_invoices()
    assert any(r.job_id == j for r in rows)
    # Before any payment the derived status is SENT (nothing paid yet).
    inv = [r for r in rows if r.job_id == j][0]
    assert inv.status == "SENT"
    assert float(inv.total) == 1200.0
