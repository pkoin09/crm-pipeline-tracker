"""Typer command wrappers for client/user profile management.

Two subcommands (the positional-ID / callback hybrid pattern collides with
Typer's subcommand routing — an int ``user_id`` grabs "ls" before the subcommand
resolves — so the commands are split explicitly):

``crm user ls``        — list all clients (ID, name, city, state, email).
``crm user edit <id>`` — view a user's full profile, or update fields with
   ``--address``, ``--city``, ``--state``, ``--email``, ``--phone``, ``--contact``,
   ``--country``, ``--postal-code``. The profile is printed after any update so
   you always see the resulting state. (Option A: one hybrid view/edit command.)
"""

import logging
import typer
from rich.console import Console
from rich.table import Table

from crm_core.services.users import get_user, list_users, update_user

console = Console()
log = logging.getLogger(__name__)

user_app = typer.Typer(help="Client/user management")


@user_app.command("ls")
def ls() -> None:
    """List all clients/users."""
    log.debug("user ls")
    users = list_users()
    if not users:
        console.print("[dim]No users yet. Add one with `crm add <name> <title> --city <city>`.[/dim]")
        return
    table = Table(title="Clients")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="bold")
    table.add_column("City")
    table.add_column("State")
    table.add_column("Postal")
    table.add_column("Email")
    table.add_column("Phone")
    for u in users:
        table.add_row(
            str(u.id),
            u.name,
            u.city or "",
            u.state or "",
            u.postal_code or "",
            u.email or "",
            u.phone or "",
        )
    console.print(table)


@user_app.command("edit")
def edit(
    user_id: int = typer.Argument(..., help="User ID to view or update."),
    address: str = typer.Option(None, "--address", "-a", help="Street address for invoices."),
    city: str = typer.Option(None, "--city", "-c", help="City."),
    state: str = typer.Option(None, "--state", "-s", help="State or province."),
    country: str = typer.Option(None, "--country", help="Country."),
    postal_code: str = typer.Option(None, "--postal-code", "-z", help="Postal/ZIP code."),
    email: str = typer.Option(None, "--email", "-e", help="Email address."),
    phone: str = typer.Option(None, "--phone", "-p", help="Phone number."),
    contact: str = typer.Option(None, "--contact", help="Contact person at this client."),
) -> None:
    """View or update a client/user profile by ID.

    With just an ID, prints the full profile. Pass any combination of --address,
    --city, --state, --email, --phone, --contact, --postal-code, --country to
    update those fields (empty string clears a field). The updated profile is
    shown after any write.
    """
    log.debug("user view/update: user_id=%s", user_id)

    # Collect only the fields the caller actually passed (non-None). An empty
    # string "" means "clear this field" — pass it through to UPDATE.
    updates = {}
    for field, val in (
        ("address", address),
        ("city", city),
        ("state", state),
        ("country", country),
        ("postal_code", postal_code),
        ("email", email),
        ("phone", phone),
        ("contact", contact),
    ):
        if val is not None:
            updates[field] = val

    if updates:
        u = update_user(user_id, **updates)
    else:
        u = get_user(user_id)

    if u is None:
        console.print(f"[red]User #{user_id} not found.[/red]")
        raise typer.Exit(1)

    _print_user(u)


def _print_user(u) -> None:
    """Rich-formatted full profile print for a single User."""
    table = Table(title=f"Client #{u.id}: {u.name}")
    table.add_column("Field", style="cyan", no_wrap=True)
    table.add_column("Value")
    for label, val in (
        ("Name", u.name),
        ("City", u.city or ""),
        ("State", u.state or ""),
        ("Postal code", u.postal_code or ""),
        ("Country", u.country or ""),
        ("Address", u.address or ""),
        ("Email", u.email or ""),
        ("Phone", u.phone or ""),
        ("Contact", u.contact or ""),
        ("Member since", str(u.created_at) if u.created_at else ""),
    ):
        table.add_row(label, val)
    console.print(table)
