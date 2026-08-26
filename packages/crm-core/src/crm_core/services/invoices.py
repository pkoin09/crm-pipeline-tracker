"""Invoice business logic (v3: living-document + schedule + payments ledger).

An invoice is a *document* (row in ``invoices``). What the client owes lives in
``invoice_schedule`` (the "payments due" commitment); what's been received lives
in ``invoice_payments`` (the ledger). Status (SENT/PAID/PARTIAL/OVERDUE) is
**derived** from those two, never stored. Refunds are negative ledger rows.

See ``TODO.md`` (invoice-ledger memo / D1 v3) and
``crm-invoice-ledger-redesign`` project memo for the rationale.
"""

import logging
from datetime import datetime, date, timedelta
from decimal import Decimal

from crm_core.config import INVOICE_DUE_DAYS
from crm_core.db import get_db
from crm_core.models import (
    Invoice,
    InvoiceScheduleLine,
    InvoiceStatus,
    JobStatus,
)
from crm_core.services.events import log_event
from crm_core.services.jobs import get_job, update_job_status
from crm_core.utils import clean_amount, split_amount, spread_due_dates

log = logging.getLogger(__name__)


# --- creation ---------------------------------------------------------------


def create_invoice(
    job_id: int,
    amount: str,
    installments: int = 1,
    every: str = "month",
    first_due: date | None = None,
    anchor_day: int | None = None,
    memo: str | None = None,
) -> dict | None:
    """Create an invoice *document* for ``job_id`` + its schedule; return PDF args.

    ``seq`` is the job's Nth billing document (``COALESCE(MAX(seq),0)+1``).
    With ``installments > 1`` the amount is split (``utils.split_amount``) and
    spread across N scheduled due rows (``utils.spread_due_dates``). Full payment
    is the degenerate ``installments=1`` case — same machinery.

    Returns ``None`` if the job doesn't exist. The caller generates the PDF and
    advances the job to INVOICED; the event (with the PDF path) is logged there.
    """
    conn = get_db()
    row = conn.execute(
        "SELECT j.client, j.title, j.folder_path, "
        "u.id, u.name, u.city, u.address, u.state, u.postal_code, u.country, "
        "u.email, u.phone "
        "FROM jobs j LEFT JOIN users u ON j.user_id = u.id WHERE j.id = ?",
        [job_id],
    ).fetchone()
    if not row:
        log.warning("Invoice failed: job #%s not found", job_id)
        return None
    client, title, folder_path, _uid, _uname, _ucity, _uaddr, _ustate, _uzip, _ucountry, _uemail, _uphone = row
    user = {
        "name": client,  # start with the job's client name
        "address": _uaddr,
        "city": _ucity,
        "state": _ustate,
        "postal_code": _uzip,
        "country": _ucountry,
        "email": _uemail,
        "phone": _uphone,
    }

    seq = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) + 1 FROM invoices WHERE job_id = ?", [job_id]
    ).fetchone()[0]
    doc_date = datetime.now().date()

    parts = split_amount(amount, installments)
    # Single invoice: due = today + INVOICE_DUE_DAYS (the classic default). With
    # installments > 1, spread monthly (or by `every`) from the first due date.
    start = first_due or (doc_date + timedelta(days=INVOICE_DUE_DAYS))
    if installments > 1:
        due_dates = spread_due_dates(start, installments, every=every, day=anchor_day)
    else:
        due_dates = [start]

    conn.execute(
        "INSERT INTO invoices (job_id, seq, doc_date, memo, folder_path) "
        "VALUES (?, ?, ?, ?, ?)",
        (job_id, seq, doc_date, memo, folder_path),
    )
    for line, (amt, due) in enumerate(zip(parts, due_dates), start=1):
        conn.execute(
            "INSERT INTO invoice_schedule (job_id, seq, line, due_date, amount) "
            "VALUES (?, ?, ?, ?, ?)",
            (job_id, seq, line, due, Decimal(amt)),
        )

    total = sum(parts)
    log.info(
        "Created invoice (job #%s doc #%s): %s in %d installment(s)", job_id, seq, total, installments
    )
    return {
        "job_id": job_id,
        "seq": seq,
        "client": client,
        "title": title,
        "total": str(total),
        "due": due_dates[0].isoformat(),
        "schedule": [
            {"line": i + 1, "due_date": due_dates[i].isoformat(), "amount": str(parts[i])}
            for i in range(installments)
        ],
        "folder_path": folder_path,
        "user": user,
    }


# --- reading ----------------------------------------------------------------


def get_schedule(job_id: int, seq: int) -> list[InvoiceScheduleLine]:
    """The 'payments due' side of one invoice document, ordered by line."""
    conn = get_db()
    rows = conn.execute(
        "SELECT job_id, seq, line, due_date, amount "
        "FROM invoice_schedule WHERE job_id = ? AND seq = ? ORDER BY line",
        [job_id, seq],
    ).fetchall()
    return [InvoiceScheduleLine(*r) for r in rows]


def get_payments(job_id: int, seq: int) -> list:
    """The 'payments made' ledger for one invoice document, oldest first.

    Each row is ``(id, line, amount, paid_date, notes)``.
    """
    conn = get_db()
    return conn.execute(
        "SELECT id, line, amount, paid_date, notes "
        "FROM invoice_payments WHERE job_id = ? AND seq = ? ORDER BY paid_date, id",
        [job_id, seq],
    ).fetchall()


def invoice_render_payload(job_id: int, seq: int) -> dict | None:
    """Gather everything :func:`build_invoice_pdf` needs to render an invoice.

    Reuses :func:`get_job` / :func:`get_schedule` / :func:`get_payments` so the
    row-gathering SQL lives in one place. Returns the dict shape the PDF builder
    takes (``job_id, seq, client, title, total, schedule, payments,
    folder_path``) — the same contract :func:`create_invoice` returns at creation
    (with an empty ledger) — so both the ``invoice`` command (creation) and
    ``pay`` command (post-payment re-render) feed the builder identically.

    Returns ``None`` if the invoice document doesn't exist, so ``pay`` can take
    its no-op path without attempting a re-render.
    """
    conn = get_db()
    row = conn.execute(
        "SELECT j.client, j.title, j.folder_path, "
        "u.city, u.address, u.state, u.postal_code, u.country, u.email, u.phone "
        "FROM invoices i JOIN jobs j ON i.job_id = j.id "
        "LEFT JOIN users u ON j.user_id = u.id "
        "WHERE i.job_id = ? AND i.seq = ?",
        [job_id, seq],
    ).fetchone()
    if not row:
        return None
    client, title, folder_path, ucity, uaddr, ustate, uzip, ucountry, uemail, uphone = row
    user = {
        "name": client,
        "address": uaddr,
        "city": ucity,
        "state": ustate,
        "postal_code": uzip,
        "country": ucountry,
        "email": uemail,
        "phone": uphone,
    }
    schedule = get_schedule(job_id, seq)
    total = sum((Decimal(s.amount) for s in schedule), Decimal("0"))
    payments = get_payments(job_id, seq)
    return {
        "job_id": job_id,
        "seq": seq,
        "client": client,
        "title": title,
        "total": str(total),
        "schedule": [
            {"line": s.line, "due_date": s.due_date.isoformat(), "amount": str(s.amount)}
            for s in schedule
        ],
        "payments": list(payments),
        "folder_path": folder_path,
        "user": user,
    }


def _line_coverage(conn, job_id: int, seq: int) -> dict[int, Decimal]:
    """Map schedule line -> total paid against it (refunds count negative)."""
    rows = conn.execute(
        "SELECT line, COALESCE(SUM(amount), 0) "
        "FROM invoice_payments WHERE job_id = ? AND seq = ? AND line IS NOT NULL "
        "GROUP BY line",
        [job_id, seq],
    ).fetchall()
    return {r[0]: Decimal(r[1]) for r in rows}


def _derived_status(job_id: int, seq: int) -> str:
    """Compute an invoice's status from the schedule + ledger (never stored).

    PAID if total paid >= schedule total; OVERDUE if any unmet line is past due;
    PARTIAL if some amount is paid but not fully; SENT otherwise.
    """
    conn = get_db()
    schedule = conn.execute(
        "SELECT line, due_date, amount FROM invoice_schedule "
        "WHERE job_id = ? AND seq = ? ORDER BY line",
        [job_id, seq],
    ).fetchall()
    if not schedule:
        return InvoiceStatus.SENT.value
    total_due = sum(Decimal(r[2]) for r in schedule)
    coverage = _line_coverage(conn, job_id, seq)
    total_paid = sum(coverage.values())
    today = datetime.now().date()

    # `total_due > 0` is omitted on purpose: a $0 invoice (pro-bono) is satisfied the
    # moment it exists (paid $0 of $0 -> PAID). Only a document with a real
    # outstanding balance stays SENT/PARTIAL/OVERDUE. (The `owed > 0` guard that
    # lived here caused BUG: pro-bono invoices were stranded at SENT.)
    if total_paid >= total_due:
        return InvoiceStatus.PAID.value
    # Any due line past its date with less than full coverage -> overdue.
    for line, due, amt in schedule:
        if due < today and coverage.get(line, Decimal("0")) < Decimal(amt):
            return InvoiceStatus.OVERDUE.value
    if total_paid > 0:
        return InvoiceStatus.PARTIAL.value
    return InvoiceStatus.SENT.value


def list_invoices(status: str | None = None) -> list[Invoice]:
    """List invoice documents (across all jobs), optionally filtered by derived status.

    The ``status`` filter is matched against each invoice's *derived* status
    (computed from schedule+ledger), since v3 no longer stores it as a column.
    """
    conn = get_db()
    rows = conn.execute(
        "SELECT i.job_id, i.seq, j.client, i.doc_date, i.memo, i.folder_path, "
        "u.city "
        "FROM invoices i JOIN jobs j ON i.job_id = j.id "
        "LEFT JOIN users u ON j.user_id = u.id "
        "ORDER BY i.job_id, i.seq"
    ).fetchall()
    out: list[Invoice] = []
    want = status.upper() if status else None
    for job_id, seq, client, doc_date, memo, folder_path, city in rows:
        st = _derived_status(job_id, seq)
        if want and st != want:
            continue
        sched = get_schedule(job_id, seq)
        total = sum(Decimal(s.amount) for s in sched)
        paid = sum(Decimal(p[2]) for p in get_payments(job_id, seq))
        out.append(
            Invoice(
                job_id=job_id,
                seq=seq,
                client=client,
                doc_date=doc_date,
                memo=memo,
                folder_path=folder_path,
                status=st,
                total=total,
                balance=total - paid,
                city=city,
            )
        )
    return out


# --- paying -----------------------------------------------------------------


def _next_unpaid_line(conn, job_id: int, seq: int) -> int | None:
    """The lowest-numbered schedule line not yet fully covered by the ledger."""
    rows = conn.execute(
        "SELECT line, due_date, amount FROM invoice_schedule "
        "WHERE job_id = ? AND seq = ? ORDER BY line",
        [job_id, seq],
    ).fetchall()
    coverage = _line_coverage(conn, job_id, seq)
    for line, _due, amt in rows:
        if coverage.get(line, Decimal("0")) < Decimal(amt):
            return line
    return None


def record_payment(
    job_id: int,
    seq: int,
    amount: str | None = None,
    line: int | None = None,
    paid_date: date | None = None,
    notes: str | None = None,
) -> dict | None:
    """Record a payment against an invoice document; refresh the job's PAID projection.

    Default (the common ``crm pay <job> <seq>`` case): the next unpaid schedule
    line is paid in full, today. Opts in: ``line=N`` pays a specific scheduled
    line; ``amount=X`` makes it a partial (or a negative refund with ``line=None``);
    ``paid_date`` backdates.

    Emits a ``PAID`` event (``REFUND`` for negative amounts) carrying the story;
    the ledger holds the numbers. Advances the job to ``PAID`` only when the
    document is fully satisfied. Returns ``None`` if the invoice doesn't exist.
    """
    conn = get_db()
    if not conn.execute(
        "SELECT 1 FROM invoices WHERE job_id = ? AND seq = ?", [job_id, seq]
    ).fetchone():
        log.warning("Payment failed: invoice (job #%s doc #%s) not found", job_id, seq)
        return None

    pdate = paid_date or datetime.now().date()

    # No explicit line: fill the next unpaid scheduled line in full.
    if line is None and amount is None:
        line = _next_unpaid_line(conn, job_id, seq)
        if line is None:
            # No unpaid schedule line: the document is already settled (incl. a $0
            # pro-bono invoice, which is trivially satisfied). Don't write a spurious
            # $0 ledger row — return an "already paid" marker so the CLI can be calm
            # instead of erroring. (see TODO.md / invoice-ledger memo)
            log.info("Payment: invoice (job #%s doc #%s) already fully paid", job_id, seq)
            return {
                "job_id": job_id,
                "seq": seq,
                "line": None,
                "amount": "0",
                "paid_date": pdate.isoformat(),
                "already_paid": True,
            }
        row = conn.execute(
            "SELECT amount FROM invoice_schedule WHERE job_id=? AND seq=? AND line=?",
            [job_id, seq, line],
        ).fetchone()
        amt = clean_amount(str(row[0])) if row else "0"
    else:
        amt = clean_amount(amount) if amount is not None else "0"
        if line is None and Decimal(amt) >= 0:
            # A bare positive amount with no line: apply to the next unpaid line.
            line = _next_unpaid_line(conn, job_id, seq)

    pay_id = conn.execute("SELECT nextval('seq_event_id')").fetchone()[0]
    conn.execute(
        "INSERT INTO invoice_payments (id, job_id, seq, line, amount, paid_date, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [pay_id, job_id, seq, line, Decimal(amt), pdate, notes],
    )

    event_kind = "REFUND" if Decimal(amt) < 0 else JobStatus.PAID.value
    log_event(job_id, event_kind, notes=f"doc #{seq} line {line}: ${amt}")
    log.info("Payment %s (job #%s doc #%s line %s): %s", pay_id, job_id, seq, line, amt)

    # Refresh the job's PAID projection when this document is fully satisfied.
    # NOTE: stamps ``jobs.status`` + ``paid_date`` directly rather than calling
    # ``update_job_status``, which would emit a second PAID event — the per-
    # payment PAID event above is already the timeline record. The status column
    # is a denormalised fast-projection (see TODO.md D3); the ledger
    # is the source of truth, so a silent flip here is correct, not a leak.
    if job_is_fully_paid(job_id):
        job = get_job(job_id)
        if job and job.status != JobStatus.PAID.value:
            conn = get_db()
            conn.execute(
                "UPDATE jobs SET status = ?, paid_date = CURRENT_DATE WHERE id = ?",
                [JobStatus.PAID.value, job_id],
            )
    return {"job_id": job_id, "seq": seq, "line": line, "amount": str(amt), "paid_date": pdate.isoformat()}


def job_is_fully_paid(job_id: int) -> bool:
    """True when the ledger covers the schedule total across *all* the job's invoices.

    Refunds (negative rows) reduce coverage, so a net comparison is clean:
    ``SUM(schedule.amount) <= SUM(payments.amount)`` for the job, with at least
    one scheduled amount owed. (v2's COUNT-based version couldn't see partials.)
    """
    conn = get_db()
    row = conn.execute(
        "SELECT (SELECT COALESCE(SUM(amount),0) FROM invoice_schedule WHERE job_id = ?), "
        "(SELECT COALESCE(SUM(amount),0) FROM invoice_payments WHERE job_id = ?), "
        "(SELECT COUNT(*) FROM invoices WHERE job_id = ?)",
        [job_id, job_id, job_id],
    ).fetchone()
    owed, paid, has_invoice = Decimal(row[0]), Decimal(row[1]), row[2] > 0
    # `has_invoice` keeps a job that was never invoiced from reading as "paid" just
    # because owed == paid == 0. A $0 (pro-bono) invoice *is* satisfied — owed ==
    # paid == 0 with a document present — so it correctly reads fully paid.
    return has_invoice and paid >= owed


class InvoiceService:
    """Service class for invoice operations."""

    def __init__(self, db=None):
        self.db = db

    def create_invoice(
        self,
        job_id: int,
        amount: str,
        installments: int = 1,
        every: str = "month",
        first_due: date | None = None,
        anchor_day: int | None = None,
        memo: str | None = None,
    ) -> dict | None:
        return create_invoice(job_id, amount, installments, every, first_due, anchor_day, memo)

    def get_invoice(self, job_id: int, seq: int) -> dict | None:
        return get_invoice(job_id, seq)

    def list_invoices(self, status: str | None = None) -> list:
        return list_invoices(status)

    def record_payment(
        self,
        job_id: int,
        seq: int,
        line: int | None = None,
        amount: str | None = None,
        paid_date: date | None = None,
        notes: str | None = None,
    ) -> dict:
        return record_payment(job_id, seq, line, amount, paid_date, notes)

    def render_pdf(self, invoice: dict, job) -> bytes:
        return render_invoice_pdf(invoice, job)

    def render_html(self, invoice: dict, job) -> str:
        return render_invoice_html(invoice, job)
