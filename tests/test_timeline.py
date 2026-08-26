"""`crm show <job_id>` timeline view via the show command function.

Uses a real recording Rich console (``record=True``) so rendered tables — not
just the plain ``print()`` lines — are captured as the text the user would see.
"""

import typer
from rich.console import Console

from crm_core.commands import show as show_cmd
from crm_core.models import JobStatus
from crm_core.services.jobs import add_job, update_job_status


def _capture(job_id: int) -> str:
    """Run ``show`` with a recording console and return all rendered text."""
    rec = Console(record=True, width=120)
    show_cmd.console = rec
    show_cmd.show(job_id)
    return rec.export_text()


def test_show_missing_job_exits():
    with __import__("pytest").raises(typer.Exit):
        show_cmd.show(99999)


def test_show_renders_header_and_milestone_documents():
    j = add_job("Acme", "Pipeline", "https://x/", "$1,200")[0]
    update_job_status(j, JobStatus.PROPOSED.value, doc_path="jobs/001/proposal.pdf")
    update_job_status(j, JobStatus.ACCEPTED.value, doc_path="jobs/001/contract.pdf")
    update_job_status(j, JobStatus.INVOICED.value, doc_path="jobs/001/invoice_1.pdf")

    out = _capture(j)

    assert f"Job #{j}" in out
    assert "Acme" in out
    assert "INVOICED" in out
    # The timeline table renders the document paths attached to each event.
    assert "proposal.pdf" in out
    assert "contract.pdf" in out
    assert "invoice_1.pdf" in out
    assert "Timeline" in out


def test_show_on_minimal_job_shows_applied_only():
    """A freshly-added job (no milestones) still renders, with just APPLIED."""
    j = add_job("Beta", "Website", "", "$800")[0]
    out = _capture(j)
    assert "APPLIED" in out
    assert "Beta" in out
