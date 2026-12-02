"""CLI entrypoint and command wiring."""

import typer

from crm_core.commands import register
from crm_core.config import setup_logging
from crm_core.db import CRMDBLockedError

app = typer.Typer(help="Minimal Freelance CRM & Pipeline CLI")

# Wire up all commands onto the shared app at import time so that both
# `python -m crm` and the `crm` console script see them.
register(app)


def main() -> None:
    """Console entry point: set up logging, then run the CLI.

    A held cross-process write lock that survives the retry window surfaces as a
    :class:`CRMDBLockedError` rather than Typer's raw-exception traceback, so
    the user gets a calm message + exit 1 instead of a stack trace.
    """
    setup_logging()
    try:
        app()
    except CRMDBLockedError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
