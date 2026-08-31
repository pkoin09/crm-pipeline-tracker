"""Typer wrapper for proposal generation through the shared document service."""

import typer
from rich.console import Console
from crm_core.services.documents import generate_proposal

console = Console()


def proposal(job_id: int) -> None:
    """Generate the job's proposal PDF."""
    try:
        document = generate_proposal(job_id)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    console.print(f"[bold green]✓ Created[/bold green] {document['path']}")
