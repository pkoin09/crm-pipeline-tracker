"""Per-job invoice numbering: each job has its own (seq) sequence.

Covers current-context.md D1 — the composite key (job_id, seq) that resolves
the invoice-level half of BUG-1 (global sequence restarting after a DB wipe).
"""

from crm.services.invoices import (
    create_invoice,
    job_is_fully_paid,
    list_invoices,
    mark_paid,
)
from crm.services.jobs import add_job


def _make_job(client="Acme", title="Pipeline"):
    return add_job(client, title, "", "$1,200")[0]


def test_each_job_starts_at_seq_1():
    """Two jobs each get their own seq 1 — no cross-job collision (the BUG-1 fix)."""
    j1 = _make_job("Acme")
    j2 = _make_job("Beta")
    r1 = create_invoice(j1, "$1,200")
    r2 = create_invoice(j2, "$800")
    assert r1["seq"] == 1
    assert r2["seq"] == 1
    assert r1["job_id"] == j1
    assert r2["job_id"] == j2


def test_installments_for_one_job_increment_seq():
    """A second invoice for the SAME job is seq 2; a different job still starts at 1."""
    j1 = _make_job("Acme")
    j2 = _make_job("Beta")
    assert create_invoice(j1, "$1,200")["seq"] == 1
    assert create_invoice(j1, "$1,200")["seq"] == 2
    assert create_invoice(j1, "$1,200")["seq"] == 3
    assert create_invoice(j2, "$800")["seq"] == 1  # job 2 independent


def test_mark_paid_by_composite_key():
    """Paying one installment doesn't mark the job fully paid while others are unpaid."""
    j = _make_job("Acme")
    create_invoice(j, "$1,200")  # seq 1
    create_invoice(j, "$1,200")  # seq 2 (installment)

    assert mark_paid(j, 1) is True
    assert job_is_fully_paid(j) is False  # seq 2 still SENT

    assert mark_paid(j, 2) is True
    assert job_is_fully_paid(j) is True


def test_mark_paid_missing_returns_false():
    """A non-existent invoice returns False, not a silent success."""
    j = _make_job("Acme")
    create_invoice(j, "$1,200")  # only seq 1 exists
    assert mark_paid(j, 99) is False       # wrong seq
    assert mark_paid(999, 1) is False      # wrong job


def test_list_invoices_carries_composite_key():
    j1 = _make_job("Acme")
    j2 = _make_job("Beta")
    create_invoice(j1, "$1,200")
    create_invoice(j2, "$800")
    rows = list_invoices()
    keys = {(r.job_id, r.seq) for r in rows}
    assert (j1, 1) in keys
    assert (j2, 1) in keys
    assert all(r.seq == 1 for r in rows)  # both at seq 1
