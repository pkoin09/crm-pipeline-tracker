"""Typer command wrapper: `crm show <job_id>` — a job's lifecycle timeline."""

import logging
import typer
from rich.console import Console
from rich.table import Table

from crm_core.services.events import list_events
from crm_core.commands.job_ref import JOB_HELP, job_or_exit

console = Console()
log = logging.getLogger(__name__)


def show(job_ref: str = typer.Argument(..., metavar="JOB", help=JOB_HELP)) -> None:
    """Show a job and its full lifecycle timeline (milestones in order)."""
    log.debug("show command: job=%s", job_ref)
    job = job_or_exit(job_ref)
    job_id = job.id

    client_label = f"{job.client}" + (f" ({job.city})" if job.city else "")
    console.print(
        f"[bold]Job #{job.id}:[/bold] {job.title} for [bold]{client_label}[/bold]"
    )
    console.print(f"  [dim]status:[/dim] {job.status}")
    console.print(f"  [dim]pay:[/dim] {job.pay or 'TBD'}  [dim]url:[/dim] {job.url or 'N/A'}")
    console.print(f"  [dim]applied:[/dim] {job.applied_date}  [dim]follow-up:[/dim] {job.follow_up_date}")

    milestones = {
        "proposed_date": "PROPOSED",
        "contract_date": "CONTRACTED",
        "invoice_date": "INVOICED",
        "paid_date": "PAID",
    }
    dates = [
        f"{label} {getattr(job, col)}"
        for col, label in milestones.items()
        if getattr(job, col) is not None
    ]
    if dates:
        console.print(f"  [dim]milestones:[/dim] " + "  ".join(dates) + "\n")

    events = list_events(job_id)
    table = Table(title=f"Timeline (job #{job_id})")
    table.add_column("When", style="cyan")
    table.add_column("Event", style="bold")
    table.add_column("Document / notes")
    for _id, kind, doc_path, occurred_at, notes in events:
        detail = doc_path or notes or "-"
        table.add_row(str(occurred_at), kind, str(detail))
    console.print(table)
