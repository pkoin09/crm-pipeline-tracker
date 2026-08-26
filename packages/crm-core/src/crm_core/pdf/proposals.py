"""Proposal PDF builder (initial implementation)."""

import logging
from pathlib import Path

from crm_core.pdf.base import write_pdf

log = logging.getLogger(__name__)


def build_proposal_pdf(
    job_id: int,
    client: str,
    title: str,
    pay: str | None,
    url: str | None,
    folder_path: str,
    extra_notes: str = "",
) -> str:
    """Write proposal.pdf for a job; return the output path.

    ``extra_notes`` – free‑form paragraph (or multiple lines) that will be inserted
    before the signature block. Empty string yields the original layout.
    """
    out = Path(folder_path) / "proposal.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    # Build content list; insert extra notes if provided.
    content = [
        f"Proposal for {client}",
        "",
        f"Project: {title}",
        f"Proposed Compensation: {pay or 'TBD'}",
        f"Job URL: {url or 'N/A'}",
        "",
        "We look forward to working together. This proposal is valid for 14 days.",
    ]
    if extra_notes:
        # Preserve paragraph line‑breaks as separate list entries.
        for line in extra_notes.splitlines():
            content.append(line)
        content.append("")
    content.extend(
        [
            "Signature (Freelancer): ____________________   Date: __________",
            "Signature (Client):     ____________________   Date: __________",
        ]
    )
    write_pdf(str(out), f"Proposal - Job #{job_id}", content)
    log.info("Created proposal for job #%s at %s", job_id, out)
    return str(out)
