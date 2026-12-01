"""`crm messages ls <job_id>` — the conversation thread for a job.

Meetings (including email-style touchpoints like 'Finalization email') are this
CRM's conversation records. `messages ls` renders them as a focused thread for a
single job, oldest first, so you can see where the conversation left off without
the full milestone timeline that `crm show` renders.
"""

import typer
from rich.console import Console
from rich.table import Table

from crm_core.commands.job_ref import JOB_HELP, job_or_exit
from crm_core.services.meetings import list_meetings

console = Console()

message_app = typer.Typer(help="Conversation / meeting notes for a job")


@message_app.command("ls")
def ls(
    job: str = typer.Argument(..., help="Job whose conversation thread to review. " + JOB_HELP),
) -> None:
    """Show the meeting/notes thread for a job, oldest first."""
    job_id = job_or_exit(job).id
    meetings = list_meetings(job_id)
    if not meetings:
        console.print(f"[dim]No messages for job #{job_id} yet.[/dim]")
        return
    table = Table(title=f"Messages — job #{job_id}")
    table.add_column("Date", style="cyan")
    table.add_column("Time", style="cyan")
    table.add_column("Type", style="bold")
    table.add_column("Notes")
    for m in meetings:
        table.add_row(
            str(m.meeting_date),
            str(m.meeting_time) if m.meeting_time else "",
            m.title,
            m.notes or "",
        )
    console.print(table)
