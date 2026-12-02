"""Contract PDF builder."""

import logging
from pathlib import Path

from crm_core.pdf.base import write_pdf

log = logging.getLogger(__name__)


def build_contract_pdf(
    job_id: int,
    client: str,
    title: str,
    pay: str | None,
    url: str | None,
    folder_path: str,
) -> str:
    """Write contract.pdf for a job; return the output path."""
    out = Path(folder_path) / "contract.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_pdf(
        str(out),
        f"Contract - Job #{job_id}",
        [
            f"This agreement is made between the freelancer and {client}.",
            "",
            f"Scope of Work: {title}",
            f"Compensation: {pay or 'TBD'}",
            f"Job URL: {url or 'N/A'}",
            "",
            "Payment is due upon completion. Intellectual property remains with "
            "the freelancer until full payment is received.",
            "",
            "Signature (Freelancer): ____________________   Date: __________",
            "Signature (Client):     ____________________   Date: __________",
        ],
    )
    log.info("Created contract for job #%s at %s", job_id, out)
    return str(out)
