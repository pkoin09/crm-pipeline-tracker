"""Thin Typer command wrappers around the services layer.

Commands are plain functions (no decorator) so they can be unit-tested
without Typer; :func:`register` wires them onto the shared ``app``.
"""

import typer


def register(app: typer.Typer) -> None:
    """Register all CLI commands onto the given Typer app."""
    from crm_core.commands import (
        contracts,
        invoices,
        jobs,
        messages,
        proposals,
        meetings,
        show,
        users,
    )

    # Register meeting subcommands under the "meeting" namespace
    app.add_typer(meetings.meeting_app, name="meeting")
    app.add_typer(messages.message_app, name="messages")
    app.add_typer(users.user_app, name="user")
    app.command()(jobs.add)
    app.command()(jobs.ls)
    app.command()(jobs.status)
    app.command()(invoices.invoice)
    app.command()(invoices.invoices)
    app.command()(invoices.pay)
    app.command()(contracts.contract)
    app.command()(proposals.proposal)
    app.command()(show.show)
