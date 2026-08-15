"""Typer command wrapper for proposal generation."""

import logging
import typer
from rich.console import Console

from crm.models import JobStatus
from crm.services.jobs import get_job, update_job_status

console = Console()
log = logging.getLogger(__name__)


def proposal(job_id: int) -> None:
    """Generate a proposal PDF for a job."""
    log.debug("proposal command: job_id=%s", job_id)
    job = get_job(job_id)
    if job is None:
        console.print(f"[red]Job #{job_id} not found.[/red]")
        raise typer.Exit(1)

    from crm.pdf.proposals import build_proposal_pdf

    out = build_proposal_pdf(
        job.id, job.client, job.title, job.pay, job.url, job.folder_path
    )
    update_job_status(job.id, JobStatus.PROPOSED.value, doc_path=out)
    console.print(f"[bold green]✓ Created[/bold green] {out}")
