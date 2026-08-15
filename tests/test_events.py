"""Append-only lifecycle event log + projection.

Covers current-context.md D2 (job_events as the source of truth) and D3 (jobs
status + milestone dates denormalised for fast listing).
"""

import duckdb

from crm.models import JobStatus
from crm.services.events import list_events, log_event
from crm.services.invoices import create_invoice
from crm.services.jobs import add_job, get_job, update_job_status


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


def test_paid_via_invoice_command_flow_is_fully_paid():
    """End-to-end: invoice then all-installments-paid promotes the job to PAID."""
    j = _make_job()
    update_job_status(j, JobStatus.PROPOSED.value)
    update_job_status(j, JobStatus.ACCEPTED.value)
    create_invoice(j, "$1,200")  # seq 1
    update_job_status(j, JobStatus.INVOICED.value, doc_path="jobs/001/invoice_1.pdf")
    update_job_status(j, JobStatus.PAID.value)
    assert get_job(j).status == JobStatus.PAID.value
    kinds = [e[1] for e in list_events(j)]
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
