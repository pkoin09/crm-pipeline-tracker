"""Append-only lifecycle event log + projection.

Covers the job-history design (docs/design-notes.md): job_events as the source
of truth, with jobs status + milestone dates denormalised for fast listing. PAID is now *derived*
via the payments ledger (schema v3), not stamped by a manual status update.
"""

import duckdb

from crm_core.models import JobStatus
from crm_core.services.events import list_events, log_event
from crm_core.services.invoices import create_invoice, record_payment
from crm_core.services.jobs import add_job, get_job, update_job_status


def _make_job():
    return add_job("Acme", "Pipeline", "", "$1,200")[0]


def test_add_job_emits_applied_event():
    j = _make_job()
    events = list_events(j)
    assert len(events) == 1
    _, kind, _doc, _ts, notes = events[0]
    assert kind == JobStatus.APPLIED.value
    assert notes == "Pipeline"


def test_update_status_emits_event_and_stamps_milestone_date():
    j = _make_job()
    update_job_status(j, JobStatus.PROPOSED.value, doc_path="jobs/001/proposal.pdf")
    job = get_job(j)
    assert job.status == JobStatus.PROPOSED.value
    assert job.proposed_date is not None
    events = list_events(j)
    kinds = [e[1] for e in events]
    assert kinds == [JobStatus.APPLIED.value, JobStatus.PROPOSED.value]
    # The PROPOSED event carries the document path.
    proposed_event = [e for e in events if e[1] == "PROPOSED"][0]
    assert proposed_event[2] == "jobs/001/proposal.pdf"


def test_each_milestone_stamps_its_own_date_column():
    j = _make_job()
    update_job_status(j, JobStatus.PROPOSED.value)
    update_job_status(j, JobStatus.ACCEPTED.value)
    update_job_status(j, JobStatus.INVOICED.value)
    update_job_status(j, JobStatus.PAID.value)
    job = get_job(j)
    assert job.proposed_date is not None
    assert job.contract_date is not None
    assert job.invoice_date is not None
    assert job.paid_date is not None


def test_paid_via_invoice_then_payment_is_fully_paid():
    """End-to-end: invoice then payments via the ledger promote the job to PAID.

    PAID is no longer stamped by hand — it's derived when the ledger covers the
    schedule. The flow emits INVOICED (on creation) and one PAID event per payment.
    """
    j = _make_job()
    update_job_status(j, JobStatus.PROPOSED.value)
    update_job_status(j, JobStatus.ACCEPTED.value)
    create_invoice(j, "$1,200")  # creation now owns the single INVOICED event
    record_payment(j, 1)  # pays the (single) schedule line in full -> PAID derived
    assert get_job(j).status == JobStatus.PAID.value
    kinds = [e[1] for e in list_events(j)]
    # APPLIED, PROPOSED, ACCEPTED, INVOICED, then PAID (derived from the ledger).
    assert kinds == ["APPLIED", "PROPOSED", "ACCEPTED", "INVOICED", "PAID"]


def test_log_event_is_append_only_and_ordered():
    j = _make_job()
    log_event(j, "NOTE", notes="first")
    log_event(j, "NOTE", notes="second")
    events = list_events(j)
    # APPLIED (from add_job) then the two notes, in append order.
    notes = [e[4] for e in events]
    assert notes[-2:] == ["first", "second"]


def test_job_events_table_is_append_only_by_shape(db: duckdb.DuckDBPyConnection):
    """job_events has the columns the event log relies on (D2)."""
    cols = {row[1] for row in db.execute("PRAGMA table_info('job_events')").fetchall()}
    assert cols == {"id", "job_id", "kind", "doc_path", "occurred_at", "notes"}


def test_invoice_and_payment_events_have_timestamps():
    """Regression: these events were inserted with NULL occurred_at, which broke /dashboard."""
    j = _make_job()
    create_invoice(j, "$1,200")
    record_payment(j, 1)
    events = list_events(j)
    kinds = {e[1] for e in events}
    assert {"INVOICED", "PAID"} <= kinds
    assert all(e[3] is not None for e in events)


def test_partial_payment_logs_payment_and_settling_payment_logs_paid():
    """A partial installment is a PAYMENT; only the one that settles the invoice is PAID."""
    j = _make_job()
    create_invoice(j, "$1,200", installments=3)
    record_payment(j, 1)  # installment 1 of 3
    assert [e[1] for e in list_events(j)][-1] == "PAYMENT"
    record_payment(j, 1)
    assert [e[1] for e in list_events(j)][-1] == "PAYMENT"
    record_payment(j, 1)  # last installment settles the invoice
    assert [e[1] for e in list_events(j)][-1] == "PAID"
    assert get_job(j).status == JobStatus.PAID.value
