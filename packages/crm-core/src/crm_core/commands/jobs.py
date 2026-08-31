"""Typer command wrappers for job management."""

import logging
import typer
from rich.console import Console
from rich.table import Table

from crm_core.config import DEFAULT_JOB_STATUS
from crm_core.db import get_db
from crm_core.services.jobs import add_job, list_jobs, update_job_status

console = Console()
log = logging.getLogger(__name__)


def add(
    client: str,
    title: str,
    url: str = "",
    pay: str = "",
    city: str = typer.Option(
        None,
        "--city",
        "-c",
        help="Client city — disambiguates same-named clients (two 'Jane Doe' users).",
    ),
    client_id: int = typer.Option(None, "--client-id", help="Explicitly select an existing client ID."),
    new_client: bool = typer.Option(False, "--new-client", help="Create a separate client profile, even when the name matches."),
) -> None:
    """Log a new job application and create its local folder."""
    log.debug("add: client=%r title=%r city=%r", client, title, city)
    if client_id is not None and new_client:
        raise typer.BadParameter("Use either --client-id or --new-client, not both.")
    if client_id is None and not new_client:
        conn = get_db()
        try:
            matches = conn.execute(
                "SELECT id, name, city, email FROM users WHERE lower(trim(name))=lower(trim(?)) ORDER BY id",
                [client],
            ).fetchall()
        finally:
            conn.close()
        if matches:
            console.print("[yellow]A matching name does not identify the client. No job was created.[/yellow]")
            for identity, name, location, email in matches:
                console.print(f"  #{identity}: {name} | {location or 'No city'} | {email or 'No email'}")
            console.print("Repeat with --client-id ID to select one, or --new-client for a different person.")
            raise typer.Exit(1)
    try:
        job_id, folder = add_job(client, title, url, pay, city=city, user_id=client_id, new_client=new_client)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    console.print(
        f"[bold green]✓ Logged Job #{job_id}:[/bold green] {title} for {client}"
    )
    if city:
        console.print(f"[dim]  ({city})[/dim]")
    console.print(f"[dim]Folder: {folder}[/dim]")


def ls(
    status: str = typer.Argument(
        None,
        help="Filter by status (e.g. APPLIED). Omit to list all jobs.",
    ),
    desc: bool = typer.Option(
        False, "--desc", "-d", help="Most recent first (reverse order)."
    ),
) -> None:
    """List jobs, optionally filtered by status."""
    log.debug("ls: status=%r desc=%r", status, desc)
    jobs = list_jobs(status, desc=desc)
    title_str = "All Jobs" if status is None else f"Jobs with status: {status.upper()}"
    table = Table(title=title_str)
    table.add_column("ID", style="cyan")
    table.add_column("Client", style="bold")
    table.add_column("City")
    table.add_column("Title")
    table.add_column("Pay")
    table.add_column("Follow-up Date")
    for j in jobs:
        table.add_row(
            str(j.id), j.client, j.city or "", j.title, str(j.pay), str(j.follow_up_date)
        )
    console.print(table)


def status(
    job_id: int,
    new_status: str,
) -> None:
    """Update job status.

    Suggested canonical flow (documents advance status automatically):
    APPLIED -> PROPOSED -> ACCEPTED -> COMPLETED -> INVOICED -> PAID (or DENIED).
    Custom values (e.g. PRO_BONO) are accepted and pass through unchanged.
    """
    log.debug("status: job_id=%s new_status=%r", job_id, new_status)
    if not update_job_status(job_id, new_status):
        console.print(f"[red]Job #{job_id} not found.[/red]")
        raise typer.Exit(1)
    console.print(
        f"[bold yellow]Updated Job #{job_id} to {new_status.upper()}[/bold yellow]"
    )
