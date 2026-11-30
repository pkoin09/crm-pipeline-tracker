"""Typer command wrappers for meeting management.

Provides ``add`` and ``ls`` commands that are registered via ``crm.commands.register``.
"""

import logging
import typer
from rich.console import Console
from rich.table import Table

from crm_core.services.meetings import add_meeting, list_meetings

console = Console()
log = logging.getLogger(__name__)

meeting_app = typer.Typer(help="Meeting management commands")


@meeting_app.command("add")
def add(
    job_id: int,
    meeting_date: str,
    meeting_time: str,
    title: str,
    notes: str = typer.Argument("", help="Meeting notes"),
    description: str = typer.Option(
        "", "--description", "-d", help="Full meeting description (not stored)"
    ),
) -> None:
    log.debug(
        "add_meeting command: job=%s date=%s time=%s title=%s",
        job_id,
        meeting_date,
        meeting_time,
        title,
    )
    meeting = add_meeting(job_id, meeting_date, meeting_time, title, notes, description)
    console.print(
        f"[bold green]✓ Created meeting #{meeting.id} for job #{job_id}: {title}[/bold green]"
    )


@meeting_app.command("ls")
def ls(
    job_id: int = typer.Option(None, "--job", "-j", help="Filter by job ID"),
) -> None:
    """List meetings, optionally filtered by job ID."""
    meetings = list_meetings(job_id)
    title = "Meetings" if job_id is None else f"Meetings for job #{job_id}"
    table = Table(title=title)
    table.add_column("ID", style="cyan")
    table.add_column("Job ID", style="magenta")
    table.add_column("Date", style="green")
    table.add_column("Title", style="bold")
    table.add_column("Notes")
    for m in meetings:
        table.add_row(
            str(m.id),
            str(m.job_id),
            str(m.meeting_date),
            m.title,
            m.notes or "",
        )
    console.print(table)
