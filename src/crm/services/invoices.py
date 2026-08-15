"""Invoice business logic."""

import logging
from datetime import datetime, timedelta

from crm.config import INVOICE_DUE_DAYS
from crm.db import get_db
from crm.models import Invoice, InvoiceStatus
from crm.utils import clean_amount

log = logging.getLogger(__name__)

_INVOICE_COLUMNS = (
    "i.job_id, i.seq, j.client, i.amount, i.status, i.due_date, i.paid_date"
)


def create_invoice(job_id: int, amount: str) -> dict | None:
    """Create an invoice row for ``job_id`` and return details for PDF generation.

    Invoice numbers are *per-job*: the sequence ``seq`` is computed as
    ``COALESCE(MAX(seq), 0) + 1`` within the job, so a job's first invoice is
    seq 1, its second is seq 2, etc. Two different jobs each get their own seq 1
    — see ``current-context.md`` D1.

    Returns ``None`` if the job doesn't exist.
    """
    conn = get_db()
    row = conn.execute(
        "SELECT client, title, folder_path FROM jobs WHERE id = ?", [job_id]
    ).fetchone()
    if not row:
        log.warning("Invoice failed: job #%s not found", job_id)
        return None
    client, title, folder_path = row

    seq = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) + 1 FROM invoices WHERE job_id = ?", [job_id]
    ).fetchone()[0]
    due = datetime.now().date() + timedelta(days=INVOICE_DUE_DAYS)
    amount = clean_amount(amount)

    conn.execute(
        "INSERT INTO invoices (job_id, seq, amount, status, due_date) "
        "VALUES (?, ?, ?, ?, ?)",
        (job_id, seq, amount, InvoiceStatus.SENT.value, due),
    )
    log.info("Created invoice (job #%s seq #%s) for %s", job_id, seq, amount)
    return {
        "job_id": job_id,
        "seq": seq,
        "client": client,
        "title": title,
        "amount": amount,
        "due": due.isoformat(),
        "folder_path": folder_path,
    }


def list_invoices(status: str | None = None) -> list[Invoice]:
    """List invoices, optionally filtered by status."""
    conn = get_db()
    if status:
        rows = conn.execute(
            f"SELECT {_INVOICE_COLUMNS} FROM invoices i "
            "JOIN jobs j ON i.job_id = j.id WHERE i.status = ?",
            [status.upper()],
        ).fetchall()
    else:
        rows = conn.execute(
            f"SELECT {_INVOICE_COLUMNS} FROM invoices i "
            "JOIN jobs j ON i.job_id = j.id"
        ).fetchall()
    return [Invoice(*r) for r in rows]


def mark_paid(job_id: int, seq: int) -> bool:
    """Mark a single invoice (job_id, seq) as paid.

    Returns ``True`` if the invoice was found and updated, ``False`` otherwise.
    Does not advance the job's own status — the calling command decides whether
    to do so (e.g. promote a job to PAID once all its invoices have cleared).
    """
    conn = get_db()
    # DuckDB's Python cursor.rowcount is always -1, so we check existence
    # explicitly rather than relying on the UPDATE's affected-row count.
    if not conn.execute(
        "SELECT 1 FROM invoices WHERE job_id = ? AND seq = ?", [job_id, seq]
    ).fetchone():
        log.warning("Pay failed: invoice (job #%s, seq #%s) not found", job_id, seq)
        return False
    conn.execute(
        "UPDATE invoices SET status = ?, paid_date = CURRENT_DATE "
        "WHERE job_id = ? AND seq = ?",
        [InvoiceStatus.PAID.value, job_id, seq],
    )
    log.info("Invoice (job #%s, seq #%s) marked PAID", job_id, seq)
    return True


def job_is_fully_paid(job_id: int) -> bool:
    """True when every invoice for the job is PAID (and at least one exists)."""
    conn = get_db()
    total, paid = conn.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS paid "
        "FROM invoices WHERE job_id = ?",
        [InvoiceStatus.PAID.value, job_id],
    ).fetchone()
    return total > 0 and paid == total
