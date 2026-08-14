"""Invoice PDF builder."""

import logging
from pathlib import Path

from crm.pdf.base import write_pdf

log = logging.getLogger(__name__)


def build_invoice_pdf(
    inv_id: int,
    client: str,
    title: str,
    amount: str,
    due_date: str,
    folder_path: str,
) -> str:
    """Write invoice.pdf for an invoice; return the output path."""
    out = Path(folder_path) / "invoice.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_pdf(
        str(out),
        f"Invoice #{inv_id}",
        [
            f"BILL TO: {client}",
            f"RE: {title}",
            f"AMOUNT: {amount}",
            "STATUS: SENT",
            f"DUE DATE: {due_date}",
            "",
            "Please remit payment by the due date above.",
        ],
    )
    log.info("Created invoice PDF #%s at %s", inv_id, out)
    return str(out)
