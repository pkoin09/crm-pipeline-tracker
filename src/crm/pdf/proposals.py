"""Proposal PDF builder (initial implementation)."""

import logging
from pathlib import Path

from crm.pdf.base import write_pdf

log = logging.getLogger(__name__)


def build_proposal_pdf(
    job_id: int,
    client: str,
    title: str,
    pay: str | None,
    url: str | None,
    folder_path: str,
) -> str:
    """Write proposal.pdf for a job; return the output path."""
    out = Path(folder_path) / "proposal.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_pdf(
        str(out),
        f"Proposal - Job #{job_id}",
        [
            f"Proposal for {client}",
            "",
            f"Project: {title}",
            f"Proposed Compensation: {pay or 'TBD'}",
            f"Job URL: {url or 'N/A'}",
            "",
            "We look forward to working together. This proposal is valid for 14 days.",
            "",
            "Signature (Freelancer): ____________________   Date: __________",
            "Signature (Client):     ____________________   Date: __________",
        ],
    )
    log.info("Created proposal for job #%s at %s", job_id, out)
    return str(out)
