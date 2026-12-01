"""Commands accept a job by name as well as by ID (`crm meeting add jane ...`)."""

from typer.testing import CliRunner

from crm_core.cli import app
from crm_core.services.jobs import add_job
from crm_core.services.meetings import list_meetings

runner = CliRunner()


def test_meeting_add_by_client_name():
    job_id, _ = add_job("Jane Doe", "Portfolio site", "", "$500")
    res = runner.invoke(
        app, ["meeting", "add", "jane", "9/1/24", "4:45pm", "Kickoff email follow-up", "Sent recap"]
    )
    assert res.exit_code == 0, res.output
    assert "Jane Doe – Portfolio site" in res.output
    assert [m.title for m in list_meetings(job_id)] == ["Kickoff email follow-up"]


def test_meeting_add_by_id_still_works():
    job_id, _ = add_job("Acme Corp", "Data pipeline", "", "$1,200")
    res = runner.invoke(app, ["meeting", "add", f"#{job_id}", "2024-09-02", "10:00", "Follow-up"])
    assert res.exit_code == 0, res.output
    assert len(list_meetings(job_id)) == 1


def test_ambiguous_name_lists_matches_and_saves_nothing():
    a, _ = add_job("Jane Doe", "Portfolio site", "", "$500")
    b, _ = add_job("Janet Smith", "SEO audit", "", "$300")
    res = runner.invoke(app, ["meeting", "add", "jan", "9/1/24", "4:45pm", "Call"])
    assert res.exit_code == 1
    assert f"#{a}" in res.output and f"#{b}" in res.output
    assert list_meetings(a) == [] and list_meetings(b) == []


def test_unknown_name_fails_cleanly():
    add_job("Acme Corp", "Data pipeline", "", "$1,200")
    res = runner.invoke(app, ["messages", "ls", "nobody"])
    assert res.exit_code == 1
    assert "No job matches 'nobody'" in res.output


def test_show_and_meeting_ls_accept_names():
    job_id, _ = add_job("Jane Doe", "Portfolio site", "", "$500")
    assert runner.invoke(app, ["show", "jane"]).exit_code == 0
    assert runner.invoke(app, ["meeting", "ls", "--job", "jane"]).exit_code == 0


def test_whole_word_beats_substring():
    jane, _ = add_job("Jane Doe", "Portfolio site", "", "$500")
    add_job("Janet Smith", "SEO audit", "", "$300")
    res = runner.invoke(app, ["meeting", "add", "jane", "9/1/24", "4:45pm", "Call"])
    assert res.exit_code == 0, res.output
    assert len(list_meetings(jane)) == 1
