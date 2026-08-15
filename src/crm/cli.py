"""CLI entrypoint and command wiring."""

import typer

from crm.commands import register
from crm.config import setup_logging

app = typer.Typer(help="Minimal Freelance CRM & Pipeline CLI")

# Wire up all commands onto the shared app at import time so that both
# `python -m crm` and the `crm` console script see them.
register(app)


def main() -> None:
    """Console entry point: set up logging, then run the CLI."""
    setup_logging()
    app()


if __name__ == "__main__":
    main()
