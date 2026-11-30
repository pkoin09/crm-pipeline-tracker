"""Typer command wrapper for proposal generation."""

import json
import logging
from pathlib import Path

import typer
from rich.console import Console

from crm_core.models import JobStatus
from crm_core.services.jobs import get_job, update_job_status

console = Console()
log = logging.getLogger(__name__)


def proposal(job_id: int) -> None:
    """Generate a proposal PDF for a job.

    If the job's ``info.json`` contains a ``proposal_notes`` key, those
    notes are embedded in the proposal before the signature block.
    """
    log.debug("proposal command: job_id=%s", job_id)
    job = get_job(job_id)
    if job is None:
        console.print(f"[red]Job #{job_id} not found.[/red]")
        raise typer.Exit(1)

    extra = ""
    notes_path = Path(job.folder_path) / "info.json"
    try:
        data = json.loads(notes_path.read_text())
        extra = data.get("proposal_notes", "")
        if extra:
            log.debug("proposal notes loaded from %s", notes_path)
    except FileNotFoundError:
        pass
    except Exception:
        log.debug("proposal: could not read notes from %s", notes_path)

    from crm_core.pdf.proposals import build_proposal_pdf

    out = build_proposal_pdf(
        job.id,
        job.client,
        job.title,
        job.pay,
        job.url,
        job.folder_path,
        extra_notes=extra,
    )
    update_job_status(job.id, JobStatus.PROPOSED.value, doc_path=out)
    console.print(f"[bold green]✓ Created[/bold green] {out}")
