"""Invoice PDF builder."""

import logging
from pathlib import Path

from crm.pdf.base import write_pdf

log = logging.getLogger(__name__)


def build_invoice_pdf(
    job_id: int,
    seq: int,
    client: str,
    title: str,
    amount: str,
    due_date: str,
    folder_path: str,
) -> str:
    """Write invoice.pdf for an invoice; return the output path.

    Invoice numbers are per-job: the PDF is titled ``Invoice #<job_id>-<seq>``
    to match how they're referenced at the CLI (``crm pay <job> <seq>``).
    """
    out = Path(folder_path) / f"invoice_{seq}.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_pdf(
        str(out),
        f"Invoice #{job_id}-{seq}",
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
    log.info("Created invoice PDF (job #%s seq #%s) at %s", job_id, seq, out)
    return str(out)
