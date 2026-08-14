"""Invoice business logic."""

import logging
from datetime import datetime, timedelta

from crm.config import INVOICE_DUE_DAYS
from crm.db import get_db
from crm.models import Invoice, InvoiceStatus
from crm.utils import clean_amount

log = logging.getLogger(__name__)

_INVOICE_COLUMNS = (
    "i.id, i.job_id, j.client, i.amount, i.status, i.due_date, i.paid_date"
)


def create_invoice(job_id: int, amount: str) -> dict | None:
    """Create an invoice row and return its details for PDF generation.

    Returns None if the job doesn't exist.
    """
    conn = get_db()
    row = conn.execute(
        "SELECT client, title, folder_path FROM jobs WHERE id = ?", [job_id]
    ).fetchone()
    if not row:
        log.warning("Invoice failed: job #%s not found", job_id)
        return None
    client, title, folder_path = row

    inv_id = conn.execute("SELECT nextval('seq_invoice_id')").fetchone()[0]
    due = datetime.now().date() + timedelta(days=INVOICE_DUE_DAYS)
    amount = clean_amount(amount)

    conn.execute(
        "INSERT INTO invoices (id, job_id, amount, status, due_date) "
        "VALUES (?, ?, ?, ?, ?)",
        (inv_id, job_id, amount, InvoiceStatus.SENT.value, due),
    )
    log.info("Created invoice #%s for job #%s (%s)", inv_id, job_id, amount)
    return {
        "inv_id": inv_id,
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


def mark_paid(invoice_id: int) -> int | None:
    """Mark an invoice as paid; return its owning job's id, or None if not found.

    Does not advance the job's own status — the calling command decides whether
    to do so (e.g. promote a job to PAID once all its invoices have cleared).
    """
    conn = get_db()
    row = conn.execute(
        "SELECT job_id FROM invoices WHERE id = ?", [invoice_id]
    ).fetchone()
    if not row:
        log.warning("Pay failed: invoice #%s not found", invoice_id)
        return None
    job_id = row[0]
    conn.execute(
        "UPDATE invoices SET status = ?, paid_date = CURRENT_DATE "
        "WHERE id = ?",
        [InvoiceStatus.PAID.value, invoice_id],
    )
    log.info("Invoice #%s marked PAID", invoice_id)
    return job_id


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
