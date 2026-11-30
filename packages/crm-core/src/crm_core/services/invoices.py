"""Invoice business logic (v3: living-document + schedule + payments ledger).

An invoice is a *document* (row in ``invoices``). What the client owes lives in
``invoice_schedule`` (the "payments due" commitment); what's been received lives
in ``invoice_payments`` (the ledger). Status (SENT/PAID/PARTIAL/OVERDUE) is
**derived** from those two, never stored. Refunds are negative ledger rows.

See ``TODO.md`` (invoice-ledger memo / D1 v3) and
``crm-invoice-ledger-redesign`` project memo for the rationale.
"""

import logging
from functools import wraps
from threading import RLock
from datetime import datetime, date, timedelta
from decimal import Decimal

from crm_core.config import INVOICE_DUE_DAYS
from crm_core.invoice_numbers import assign_invoice_number, NUMBER_LOCK
from crm_core.db import get_db
from crm_core.models import (
    Invoice,
    InvoiceScheduleLine,
    InvoiceStatus,
)
from crm_core.utils import split_amount, spread_due_dates, parse_money

log = logging.getLogger(__name__)


_write_lock = RLock()


def _serialized_write(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        # DuckDB file locking covers separate CLI processes. Serialize writes
        # within this API process so concurrent requests cannot reuse a sequence
        # or spend the same outstanding payment balance.
        with _write_lock, NUMBER_LOCK:
            return function(*args, **kwargs)
    return wrapped


# --- creation ---------------------------------------------------------------


@_serialized_write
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

    Returns ``None`` if the job does not exist. Creation records one INVOICED
    event and refreshes the job projection atomically with the document.
    """
    total_amount = parse_money(amount)
    if total_amount < 0:
        raise ValueError("Invoice amount cannot be negative")
    if not 1 <= installments <= 12:
        raise ValueError("Installments must be between 1 and 12")
    if every not in ("month", "week", "days"):
        raise ValueError("Cadence must be month, week or days")
    if anchor_day is not None and not 1 <= anchor_day <= 31:
        raise ValueError("Anchor day must be between 1 and 31")
    conn = get_db()
    row = conn.execute(
        "SELECT folder_path FROM jobs WHERE id = ?", [job_id]
    ).fetchone()
    if not row:
        log.warning("Invoice failed: job #%s not found", job_id)
        return None
    folder_path = row[0]

    seq = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) + 1 FROM invoice_numbers WHERE job_id = ?", [job_id]
    ).fetchone()[0]
    doc_date = datetime.now().date()

    parts = split_amount(total_amount, installments)
    # Single invoice: due = today + INVOICE_DUE_DAYS (the classic default). With
    # installments > 1, spread monthly (or by `every`) from the first due date.
    start = first_due or (doc_date + timedelta(days=INVOICE_DUE_DAYS))
    if installments > 1:
        due_dates = spread_due_dates(start, installments, every=every, day=anchor_day)
    else:
        due_dates = [start]

    # Commit the document, schedule, event and status together: a failed write
    # must not leave a half-created invoice that gets duplicated on retry.
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute(
            "INSERT INTO invoices (job_id, seq, doc_date, memo, folder_path) VALUES (?, ?, ?, ?, ?)",
            [job_id, seq, doc_date, memo, folder_path],
        )
        invoice_number = assign_invoice_number(conn, job_id, seq, doc_date)
        for line, (amt, due) in enumerate(zip(parts, due_dates), start=1):
            conn.execute(
                "INSERT INTO invoice_schedule (job_id, seq, line, due_date, amount) VALUES (?, ?, ?, ?, ?)",
                [job_id, seq, line, due, amt],
            )
        _refresh_job_payment_status(conn, job_id, invoiced=True)
        conn.execute(
            "INSERT INTO job_events (id, job_id, kind, occurred_at, notes) VALUES (nextval('seq_event_id'), ?, 'INVOICED', ?, ?)",
            [job_id, datetime.now(), f"Created invoice {invoice_number}: ${total_amount}"],
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return invoice_render_payload(job_id, seq)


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
        "SELECT COALESCE(u.name, j.client), j.title, i.folder_path, i.doc_date, i.memo, "
        "u.city, u.address, u.state, u.postal_code, u.country, u.email, u.phone "
        "FROM invoices i JOIN jobs j ON i.job_id = j.id "
        "LEFT JOIN users u ON j.user_id = u.id "
        "WHERE i.job_id = ? AND i.seq = ?",
        [job_id, seq],
    ).fetchone()
    if not row:
        return None
    client, title, folder_path, doc_date, memo, ucity, uaddr, ustate, uzip, ucountry, uemail, uphone = row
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
        "invoice_number": conn.execute("SELECT number FROM invoice_numbers WHERE job_id=? AND seq=?", [job_id, seq]).fetchone()[0],
        "client": client,
        "title": title,
        "total": str(total),
        "doc_date": doc_date.isoformat(),
        "memo": memo,
        "status": _derived_status(job_id, seq),
        "balance": str(total - sum((Decimal(p[2]) for p in payments), Decimal("0"))),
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
    from crm_core.invoice_ledger import line_coverage
    schedule = conn.execute(
        "SELECT line, amount FROM invoice_schedule WHERE job_id=? AND seq=? ORDER BY line", [job_id, seq]
    ).fetchall()
    payments = conn.execute(
        "SELECT line, amount FROM invoice_payments WHERE job_id=? AND seq=? ORDER BY id", [job_id, seq]
    ).fetchall()
    return line_coverage(schedule, payments)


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
        "SELECT i.job_id, i.seq, COALESCE(u.name, j.client), i.doc_date, i.memo, i.folder_path, "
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
                invoice_number=conn.execute("SELECT number FROM invoice_numbers WHERE job_id=? AND seq=?", [job_id, seq]).fetchone()[0],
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


@_serialized_write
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

    Emits ``PAID`` when the payment settles the document, ``PAYMENT`` for a partial
    one, and ``REFUND`` for negative amounts; the event carries the story and
    the ledger holds the numbers. Advances the job to ``PAID`` only when the
    document is fully satisfied. Returns ``None`` if the invoice doesn't exist.
    """
    conn = get_db()
    if not conn.execute(
        "SELECT 1 FROM invoices WHERE job_id = ? AND seq = ?", [job_id, seq]
    ).fetchone():
        log.warning("Payment failed: invoice (job #%s doc #%s) not found", job_id, seq)
        return None

    pdate = paid_date or date.today()
    schedule = conn.execute(
        "SELECT line, amount FROM invoice_schedule WHERE job_id=? AND seq=? ORDER BY line", [job_id, seq]
    ).fetchall()
    owed = {ln: Decimal(amt) for ln, amt in schedule}
    coverage = _line_coverage(conn, job_id, seq)
    if line is not None and line not in owed:
        raise ValueError("Payment line does not exist on this invoice")
    if amount is None:
        if line is None:
            line = _next_unpaid_line(conn, job_id, seq)
        amt = owed[line] - coverage.get(line, Decimal("0")) if line is not None else Decimal("0")
        if amt <= 0:
            return {"job_id": job_id, "seq": seq, "line": line, "amount": "0.00", "paid_date": pdate.isoformat(), "already_paid": True}
    else:
        amt = parse_money(amount)
        if amt == 0:
            raise ValueError("Payment amount must not be zero")

    candidates = [line] if line is not None else list(owed)
    if amt < 0 and line is None:
        candidates.reverse()  # refunds reopen the most recently covered installments
    capacities = {ln: (owed[ln] - coverage.get(ln, Decimal("0")) if amt > 0 else coverage.get(ln, Decimal("0"))) for ln in candidates}
    if abs(amt) > sum((max(cap, Decimal("0")) for cap in capacities.values()), Decimal("0")):
        raise ValueError("Payment exceeds the outstanding balance" if amt > 0 else "Refund exceeds the amount paid")
    allocations = []
    remaining = abs(amt)
    for ln in candidates:
        allocated = min(remaining, max(capacities[ln], Decimal("0")))
        if allocated:
            allocations.append((ln, allocated if amt > 0 else -allocated))
            remaining -= allocated
    # PAID only for the payment that settles the document; earlier installments are PAYMENTs.
    if amt < 0:
        event_kind = "REFUND"
    elif sum(coverage.values(), Decimal("0")) + amt >= sum(owed.values(), Decimal("0")):
        event_kind = "PAID"
    else:
        event_kind = "PAYMENT"
    conn.execute("BEGIN TRANSACTION")
    try:
        for ln, allocated in allocations:
            conn.execute(
                "INSERT INTO invoice_payments (id, job_id, seq, line, amount, paid_date, notes) "
                "VALUES (nextval('seq_event_id'), ?, ?, ?, ?, ?, ?)",
                [job_id, seq, ln, allocated, pdate, notes],
            )
        conn.execute(
            "INSERT INTO job_events (id, job_id, kind, occurred_at, notes) VALUES (nextval('seq_event_id'), ?, ?, ?, ?)",
            [job_id, event_kind, datetime.now(), f"Invoice #{seq}: ${amt}" + (f" — {notes}" if notes else "")],
        )
        _refresh_job_payment_status(conn, job_id, paid_date=pdate)
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return {"job_id": job_id, "seq": seq, "line": allocations[0][0] if len(allocations) == 1 else None,
            "amount": str(amt), "paid_date": pdate.isoformat(), "already_paid": False}


def _refresh_job_payment_status(conn, job_id: int, *, invoiced: bool = False, paid_date: date | None = None) -> None:
    owed, paid = conn.execute(
        "SELECT (SELECT COALESCE(SUM(amount),0) FROM invoice_schedule WHERE job_id=?), "
        "(SELECT COALESCE(SUM(amount),0) FROM invoice_payments WHERE job_id=?)", [job_id, job_id]
    ).fetchone()
    status = "PAID" if paid >= owed else "INVOICED"
    conn.execute("UPDATE jobs SET status=?, paid_date=? WHERE id=?", [status, (paid_date or date.today()) if status == "PAID" else None, job_id])
    if invoiced:
        conn.execute("UPDATE jobs SET invoice_date=CURRENT_DATE WHERE id=?", [job_id])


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
        return invoice_render_payload(job_id, seq)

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
        return record_payment(job_id, seq, amount=amount, line=line, paid_date=paid_date, notes=notes)

    def render_pdf(self, invoice: dict, job=None) -> bytes:
        from weasyprint import HTML
        return HTML(string=self.render_html(invoice)).write_pdf()

    def render_html(self, invoice: dict, job=None) -> str:
        from crm_core.pdf.invoices import invoice_html
        keys = ("job_id", "seq", "client", "title", "total", "schedule", "payments", "user", "doc_date", "memo", "invoice_number")
        return invoice_html(**{key: invoice[key] for key in keys if key in invoice})
