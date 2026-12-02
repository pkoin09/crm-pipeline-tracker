"""Typer command wrappers for invoice management."""

import logging
from datetime import date

import typer
from rich.console import Console
from rich.table import Table

from crm_core.services.invoices import (
    create_invoice,
    get_payments,
    get_schedule,
    invoice_render_payload,
    job_is_fully_paid,
    list_invoices,
    record_payment,
)
from crm_core.utils import parse_date

console = Console()
log = logging.getLogger(__name__)


def invoice(
    job_id: int,
    amount: str,
    installments: int = typer.Option(1, "--installments", "-n", help="Split into N scheduled lines."),
    every: str = typer.Option("month", "--every", help="month|week (installment cadence)."),
    due: str = typer.Option(None, "--due", help="First due date (M/D/YY or YYYY-MM-DD). Defaults to +14d."),
    anchor: int = typer.Option(None, "--on", help="Day-of-month to anchor monthly due dates."),
    memo: str = typer.Option(None, "--memo", help="Free-text line items / notes on the invoice."),
) -> None:
    """Create an invoice (optionally in installments), record it, generate its PDF."""
    log.debug("invoice command: job_id=%s amount=%r installments=%s", job_id, amount, installments)
    first_due = parse_date(due) if due else None
    result = create_invoice(
        job_id,
        amount,
        installments=installments,
        every=every,
        first_due=first_due,
        anchor_day=anchor,
        memo=memo,
    )
    if result is None:
        console.print(f"[red]Job #{job_id} not found.[/red]")
        raise typer.Exit(1)

    from crm_core.pdf.invoices import build_invoice_pdf

    out = build_invoice_pdf(
        result["job_id"],
        result["seq"],
        result["client"],
        result["title"],
        result["total"],
        result["schedule"],
        [],  # no payments yet on creation
        result["folder_path"],
        user=result["user"], doc_date=result["doc_date"], memo=result["memo"], invoice_number=result["invoice_number"],
    )
    # Creation already records the invoice milestone; attach the generated path.
    from crm_core.db import get_db
    get_db().execute("UPDATE job_events SET doc_path=? WHERE id=(SELECT MAX(id) FROM job_events WHERE job_id=? AND kind='INVOICED')", [out, job_id])
    # A $0 (pro-bono) invoice is satisfied at creation — advance to PAID right away
    # so the job isn't stranded at INVOICED with a `crm pay` step that has nothing
    # to pay (see docs/design-notes.md#invoices-one-living-document-per-bill).
    if job_is_fully_paid(job_id):
        console.print(
            f"[bold green]✓ Job #{job_id} fully satisfied ($0.00 balance) -> status PAID.[/bold green]"
        )
    if installments > 1:
        console.print(
            f"[bold green]✓ Created[/bold green] invoice {result['invoice_number']} "
            f"({installments} installments, {result['total']} total) -> {out}"
        )
    else:
        console.print(f"[bold green]✓ Created[/bold green] invoice {result['invoice_number']} ({result['total']}) -> {out}")


def invoices(
    status: str = typer.Option(
        None, "--status", "-s", help="Filter by derived status (SENT/PAID/PARTIAL/OVERDUE)."
    ),
) -> None:
    """List invoice documents, optionally filtered by derived status."""
    log.debug("invoices command: status=%r", status)
    rows = list_invoices(status)
    table = Table(title="Invoices")
    table.add_column("Job", style="bold")
    table.add_column("Seq", style="cyan")
    table.add_column("Invoice")
    table.add_column("Client")
    table.add_column("City")
    table.add_column("Total")
    table.add_column("Balance", style="yellow")
    table.add_column("Status")
    table.add_column("Doc date")
    for i in rows:
        table.add_row(
            str(i.job_id),
            str(i.seq),
            i.invoice_number or "",
            i.client,
            i.city or "",
            f"${i.total}" if i.total is not None else "-",
            f"${i.balance}" if i.balance is not None else "-",
            str(i.status),
            str(i.doc_date),
        )
    console.print(table)


def pay(
    job_id: int,
    seq: int,
    line: int = typer.Option(None, "--line", help="Pay a specific schedule line."),
    amount: str = typer.Option(None, "--amount", help="Partial amount (negative = refund)."),
    on_date: str = typer.Option(None, "--date", help="Payment date (M/D/YY). Defaults to today."),
) -> None:
    """Record a payment against an invoice document.

    With no options, pays the next unpaid schedule line in full, today.
    ``--line N`` targets a specific scheduled line; ``--amount X`` makes a
    partial (or, with no line, a negative refund); ``--date D`` backdates.
    """
    log.debug("pay command: job_id=%s seq=%s line=%s amount=%r", job_id, seq, line, amount)
    paid_date = parse_date(on_date) if on_date else None
    result = record_payment(job_id, seq, amount=amount, line=line, paid_date=paid_date)
    if result is None:
        console.print(f"[red]Invoice (job #{job_id} doc #{seq}) not found.[/red]")
        raise typer.Exit(1)
    if result.get("already_paid"):
        # Nothing new to record against the ledger (e.g. a $0 pro-bono doc, or an
        # invoice that's already settled). Don't re-render the PDF; surface a calm
        # line instead of erroring. (see docs/design-notes.md#invoices-one-living-document-per-bill)
        console.print(f"[green]✓ Invoice #{job_id}-{seq} is already fully paid.[/green]")
        return

    # The invoice PDF is a living document: re-render it so the ledger that just
    # changed (schedule / paid-so-far / balance) is what the client sees. A
    # refund (negative) and a partial payment both change that ledger, so this
    # runs for every successful write, not just the final one.
    payload = invoice_render_payload(job_id, seq)
    if payload is not None:
        from crm_core.pdf.invoices import build_invoice_pdf

        out = build_invoice_pdf(
            payload["job_id"],
            payload["seq"],
            payload["client"],
            payload["title"],
            payload["total"],
            payload["schedule"],
            payload["payments"],
            payload["folder_path"],
            user=payload["user"], doc_date=payload["doc_date"], memo=payload["memo"], invoice_number=payload["invoice_number"],
        )
        log.info("Re-rendered invoice PDF (job #%s doc #%s) at %s", job_id, seq, out)

    if job_is_fully_paid(job_id):
        console.print(f"[bold green]✓ Job #{job_id} fully paid -> status PAID.[/bold green]")
    else:
        # Calm single line for the common partial case (was two lines in v2).
        console.print(
            f"[green]✓[/green] Paid line {result['line']} of invoice {payload['invoice_number']}: "
            f"${result['amount']} (dated {result['paid_date']})."
        )
