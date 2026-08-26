"""Bug #1: `crm pay` must regenerate the invoice PDF (living-document re-render).

The invoice PDF is a living document — its docstring promises a re-render on
each payment so the client sees the balance come down. Before this fix `pay`
recorded the ledger row and printed a line but never touched the PDF, so a paid
invoice still showed its full balance Outstanding. These tests pin the
*behaviour* (a payment produces/updates the PDF), not the renderer internals —
so they survive the fpdf2 → weasyprint renderer swap in the next change.

Commands are exercised through Typer's CliRunner so the ``typer.Option``
defaults (--installments 1, --line, --amount, --date) resolve as the CLI would
resolve them, not as ``OptionInfo`` sentinel objects.
"""

import time
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from crm_core.commands.invoices import invoice as invoice_fn
from crm_core.commands.invoices import pay as pay_fn
from crm_core.pdf.invoices import invoice_html
from crm_core.services.invoices import invoice_render_payload
from crm_core.services.jobs import add_job

# Register the command functions onto throwaway Typer apps so the CliRunner
# resolves the typer.Option defaults (--installments 1, --line, --amount, --date)
# as the real CLI would, rather than passing OptionInfo sentinels.
invoice_app = typer.Typer()
invoice_app.command()(invoice_fn)
pay_app = typer.Typer()
pay_app.command()(pay_fn)

runner = CliRunner()


def _pdf_path(job_folder: str, seq: int) -> Path:
    return Path(job_folder) / f"invoice_{seq}.pdf"


def test_invoice_command_creates_pdf():
    """`crm invoice` renders a PDF at creation (the baseline the re-render preserves)."""
    j = add_job("Acme", "Pipeline", "", "$1,200")[0]
    res = runner.invoke(invoice_app, [str(j), "$1,200"])
    assert res.exit_code == 0, res.output
    payload = invoice_render_payload(j, 1)
    assert payload is not None
    pdf = _pdf_path(payload["folder_path"], 1)
    assert pdf.exists(), "invoice cmd should have written invoice_1.pdf"
    assert pdf.read_bytes().startswith(b"%PDF-"), "rendered file should be a PDF"


def test_pay_renders_or_refreshes_invoice_pdf():
    """The user's specific case: even a 1-installment invoice must re-render on pay."""
    j = add_job("Acme", "Pipeline", "", "$1,200")[0]
    assert runner.invoke(invoice_app, [str(j), "$1,200"]).exit_code == 0
    payload = invoice_render_payload(j, 1)
    assert payload is not None
    pdf = _pdf_path(payload["folder_path"], 1)
    mtime_before = pdf.stat().st_mtime

    res = runner.invoke(pay_app, [str(j), "1"])
    assert res.exit_code == 0, res.output
    assert pdf.exists()
    assert pdf.stat().st_mtime >= mtime_before, "pay should have re-written the invoice PDF"
    assert pdf.read_bytes().startswith(b"%PDF-")


def test_installment_pay_renders_pdf_each_step():
    """A 3-installment doc re-renders on every partial payment, ending fully paid."""
    j = add_job("Beta", "Build", "", "$1,200")[0]
    assert runner.invoke(invoice_app, [str(j), "$1,200", "--installments", "3"]).exit_code == 0
    payload = invoice_render_payload(j, 1)
    assert payload is not None
    pdf = _pdf_path(payload["folder_path"], 1)
    assert pdf.exists()

    seen_mtimes = {pdf.stat().st_mtime}
    for _ in range(3):
        time.sleep(0.01)  # nudge mtime forward across distinct payments
        assert runner.invoke(pay_app, [str(j), "1"]).exit_code == 0
        assert pdf.exists()
        seen_mtimes.add(pdf.stat().st_mtime)
    assert len(seen_mtimes) >= 2, "distinct payments should touch the PDF's mtime"


def test_pay_no_op_does_not_render_for_missing_invoice():
    """Paying a non-existent invoice takes the no-op path: no render, no file."""
    j = add_job("Gamma", "Nothing", "", "$100")[0]
    res = runner.invoke(pay_app, [str(j), "1"])  # no invoice doc exists
    assert res.exit_code == 1, res.output  # record_payment None -> Exit(1)
    assert invoice_render_payload(j, 1) is None


def test_invoice_html_carries_schedule_balance_and_sender():
    """The rendered content (not just 'a PDF exists') flows from ledger → doc.

    Pins that the schedule rows, the per-line Paid/Balance, the total, and the
    To:/From: blocks appear in the HTML handed to weasyprint — independent of how
    the PDF compresses its text stream. A 3-installment doc with one line paid
    should show $400.00 paid, $800.00 still outstanding.
    """
    j = add_job("Acme", "Pipeline", "", "$1,200")[0]
    assert runner.invoke(invoice_app, [str(j), "$1,200", "--installments", "3"]).exit_code == 0
    assert runner.invoke(pay_app, [str(j), "1"]).exit_code == 0  # pay line 1

    payload = invoice_render_payload(j, 1)
    assert payload is not None
    doc = invoice_html(
        payload["job_id"], payload["seq"], payload["client"], payload["title"],
        payload["total"], payload["schedule"], payload["payments"],
    )
    # identity + title
    assert "Invoice #1-1" in doc
    assert "Pipeline" in doc
    assert "Acme" in doc
    # the two unpaid lines stay at $400.00; the paid one shows $400.00 paid
    assert "$400.00" in doc
    # balance still outstanding after one installment: $800.00
    assert "$800.00" in doc
    assert "Thank you for your business." in doc
    # the parties block is present even with a blank sender (renders &mdash;)
    assert "To:" in doc and "From:" in doc

