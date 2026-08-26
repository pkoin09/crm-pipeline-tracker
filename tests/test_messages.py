"""`crm messages ls <job_id>` — the conversation thread (Fix A).

Before this fix `crm messages ls 3` errored with "No such command 'messages'" —
the command simply didn't exist. Meetings (including email-style touchpoints like
'Finalization email') ARE this CRM's conversation records, so `messages ls`
renders them as a focused per-job thread: the quickest way to see where a
conversation left off, short of the full milestone timeline `crm show` prints.
"""

from typer.testing import CliRunner

from crm_core.cli import app
from crm_core.services.jobs import add_job
from crm_core.services.meetings import add_meeting

runner = CliRunner()


def test_messages_ls_shows_meeting_thread():
    j = add_job("Acme", "Site", "", "$100")[0]
    add_meeting(j, "2026-08-19", "10:00am", "Kickoff Call", "Discussed scope")
    add_meeting(j, "2026-08-20", "4:00pm", "Finalization email", "Project done, recap sent")
    res = runner.invoke(app, ["messages", "ls", str(j)])
    assert res.exit_code == 0, res.output
    assert "Kickoff Call" in res.output
    assert "Discussed scope" in res.output
    assert "Finalization email" in res.output


def test_messages_ls_no_meetings_is_calm():
    j = add_job("Beta", "Site", "", "$50")[0]
    res = runner.invoke(app, ["messages", "ls", str(j)])
    assert res.exit_code == 0
    assert "No messages" in res.output
