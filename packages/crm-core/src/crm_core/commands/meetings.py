"""Typer command wrappers for meeting management.

Provides ``add`` and ``ls`` commands that are registered via ``crm.commands.register``.
"""

import logging
import typer
from rich.console import Console
from rich.table import Table

from crm_core.commands.job_ref import JOB_HELP, job_or_exit
from crm_core.services.jobs import job_label
from crm_core.services.meetings import add_meeting, list_meetings

console = Console()
log = logging.getLogger(__name__)

meeting_app = typer.Typer(help="Meeting management commands")


@meeting_app.command("add")
def add(
    job: str = typer.Argument(..., help=JOB_HELP),
    meeting_date: str = typer.Argument(..., help="Date, e.g. 9/1/24 or 2024-09-01"),
    meeting_time: str = typer.Argument(..., help="Time, e.g. 4:45pm or 16:45"),
    title: str = typer.Argument(..., help="Short title, e.g. 'Kickoff call'"),
    notes: str = typer.Argument("", help="Meeting notes"),
    description: str = typer.Option(
        "", "--description", "-d", help="Full meeting description (not stored)"
    ),
) -> None:
    """Log a meeting, call, or email against a job."""
    found = job_or_exit(job)
    job_id = found.id
    log.debug(
        "add_meeting command: job=%s date=%s time=%s title=%s",
        job_id,
        meeting_date,
        meeting_time,
        title,
    )
    meeting = add_meeting(job_id, meeting_date, meeting_time, title, notes, description)
    console.print(
        f"[bold green]✓ Meeting #{meeting.id} → {job_label(found)} (job #{job_id}):[/bold green] {title}"
    )


@meeting_app.command("ls")
def ls(
    job: str = typer.Option(None, "--job", "-j", help="Filter by job. " + JOB_HELP),
) -> None:
    """List meetings, optionally filtered by job."""
    job_id = job_or_exit(job).id if job else None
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
