"""Shared CLI helper: turn a job argument (ID or name) into a Job, or exit."""

import typer

from crm_core.models import Job
from crm_core.services.jobs import JobRefError, resolve_job

JOB_HELP = "Job ID or a client/job name, e.g. 7 or jane."


def job_or_exit(ref: str | int) -> Job:
    """Resolve ``ref`` to a job; print the reason and exit 1 if it can't."""
    try:
        return resolve_job(ref)
    except JobRefError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(1)
