"""Typer command wrappers for invoice management."""

import logging
import typer
from rich.console import Console
from rich.table import Table

from crm.models import JobStatus
from crm.services.invoices import create_invoice, job_is_fully_paid, list_invoices, mark_paid
from crm.services.jobs import update_job_status

console = Console()
log = logging.getLogger(__name__)


def invoice(job_id: int, amount: str) -> None:
    """Create an invoice for a job, record it, and generate its PDF."""
    log.debug("invoice command: job_id=%s amount=%r", job_id, amount)
    result = create_invoice(job_id, amount)
    if result is None:
        console.print(f"[red]Job #{job_id} not found.[/red]")
        raise typer.Exit(1)

    from crm.pdf.invoices import build_invoice_pdf

    out = build_invoice_pdf(
        result["job_id"],
        result["seq"],
        result["client"],
        result["title"],
        result["amount"],
        result["due"],
        result["folder_path"],
    )
    # Advance the job and log the lifecycle event with the PDF's path so the
    # timeline can link back to the artefact.
    update_job_status(job_id, JobStatus.INVOICED.value, doc_path=out)
    console.print(f"[bold green]✓ Created[/bold green] {out}")


def invoices(
    status: str = typer.Option(
        None, "--status", "-s", help="Filter by SENT or PAID."
    ),
) -> None:
    """List invoices, optionally filtered by status."""
    log.debug("invoices command: status=%r", status)
    rows = list_invoices(status)
    table = Table(title="Invoices")
    table.add_column("Job", style="bold")
    table.add_column("#", style="cyan")
    table.add_column("Client")
    table.add_column("Amount")
    table.add_column("Status")
    table.add_column("Due")
    table.add_column("Paid")
    for i in rows:
        table.add_row(
            str(i.job_id), str(i.seq), i.client, str(i.amount), i.status,
            str(i.due_date), str(i.paid_date),
        )
    console.print(table)


def pay(job_id: int, seq: int) -> None:
    """Mark an invoice (per-job sequence number) as paid; advance the job to
    PAID if all its invoices are paid."""
    log.debug("pay command: job_id=%s seq=%s", job_id, seq)
    if not mark_paid(job_id, seq):
        console.print(f"[red]Invoice (job #{job_id} seq #{seq}) not found.[/red]")
        raise typer.Exit(1)
    if job_is_fully_paid(job_id):
        update_job_status(job_id, JobStatus.PAID.value)
        console.print(
            f"[bold green]✓ Job #{job_id} fully paid -> status PAID.[/bold green]"
        )
    console.print(
        f"[bold yellow]Invoice (job #{job_id} seq #{seq}) marked PAID.[/bold yellow]"
    )
