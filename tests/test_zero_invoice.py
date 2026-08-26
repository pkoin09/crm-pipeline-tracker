"""$0 (pro-bono) invoices: trivially satisfied, never stranded at INVOICED.

Regression for the realworld scenario: a $0 invoice derived SENT and `crm pay`
errored ("already fully paid" -> exit 1), because `_next_unpaid_line` treated a
0-line as already covered and `job_is_fully_paid` / `_derived_status` required
`owed > 0`. Now a $0 doc is PAID the moment it exists, `crm pay` on it is a calm
no-op, and `crm invoice` of a $0 job auto-advances the job straight to PAID.
"""

import typer
from typer.testing import CliRunner

from crm_core.commands.invoices import invoice as invoice_fn
from crm_core.commands.invoices import pay as pay_fn
from crm_core.services.invoices import (
    _derived_status,
    create_invoice,
    job_is_fully_paid,
    record_payment,
)
from crm_core.services.jobs import add_job, get_job


def _make_probono_job():
    return add_job("Acme Pro Bono", "Free Work", "", "0")[0]


def test_zero_invoice_derives_paid():
    j = _make_probono_job()
    create_invoice(j, "0")
    assert _derived_status(j, 1) == "PAID"


def test_zero_job_is_fully_paid():
    j = _make_probono_job()
    create_invoice(j, "0")
    assert job_is_fully_paid(j) is True


def test_record_payment_on_zero_invoice_returns_already_paid_marker():
    """A $0 invoice has nothing to pay; record_payment signals 'settled' (no error)."""
    j = _make_probono_job()
    create_invoice(j, "0")
    res = record_payment(j, 1)
    assert res is not None
    assert res["already_paid"] is True


def test_invoice_command_auto_advances_zero_job_to_paid():
    """`crm invoice <job> 0` marks the pro-bono job PAID right away — no `pay` needed."""
    j = _make_probono_job()
    app = typer.Typer()
    app.command()(invoice_fn)
    runner = CliRunner()
    res = runner.invoke(app, [str(j), "0"])
    assert res.exit_code == 0, res.output
    assert "status PAID" in res.output
    assert get_job(j).status == "PAID"


def test_pay_command_on_zero_invoice_is_calm_no_op():
    """`crm pay` on an already-settled $0 invoice exits 0 with a calm line."""
    j = _make_probono_job()
    app = typer.Typer()
    app.command()(invoice_fn)
    app.command()(pay_fn)
    runner = CliRunner()
    assert runner.invoke(app, ["invoice", str(j), "0"]).exit_code == 0   # invoice $0 -> PAID
    res = runner.invoke(app, ["pay", str(j), "1"])                       # pay doc 1
    assert res.exit_code == 0, res.output
    assert "already fully paid" in res.output
