import sys
import pathlib

sys.path.append(str(pathlib.Path(__file__).resolve().parents[2] / "src"))

import pytest


def test_meeting_add_and_list(monkeypatch, tmp_path):
    """Create a job, add a meeting, and verify it appears in list_meetings."""
    import crm_core.config as cfg

    # use temporary DB
    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "test.db")

    from crm_core.services.jobs import add_job
    from crm_core.services.meetings import add_meeting, list_meetings

    # create a job (client, title, url, pay)
    job_id, _ = add_job("Acme Corp", "Data Pipeline", "https://example.com", "$1,200")

    meeting = add_meeting(
        job_id, "2024-09-02", "10:00", "Follow-up", "Discuss next steps"
    )
    assert meeting.title == "Follow-up"

    # list meetings for this job
    meetings = list_meetings(job_id)
    assert any(m.id == meeting.id for m in meetings)
