"""Typer command wrapper for contract generation."""

import logging
import typer
from rich.console import Console

from crm_core.models import JobStatus
from crm_core.services.jobs import get_job, update_job_status

console = Console()
log = logging.getLogger(__name__)


def contract(job_id: int) -> None:
    """Generate a contract PDF for a job."""
    log.debug("contract command: job_id=%s", job_id)
    job = get_job(job_id)
    if job is None:
        console.print(f"[red]Job #{job_id} not found.[/red]")
        raise typer.Exit(1)

    from crm_core.pdf.contracts import build_contract_pdf

    out = build_contract_pdf(
        job.id, job.client, job.title, job.pay, job.url, job.folder_path
    )
    update_job_status(job.id, JobStatus.ACCEPTED.value, doc_path=out)
    console.print(f"[bold green]✓ Created[/bold green] {out}")
