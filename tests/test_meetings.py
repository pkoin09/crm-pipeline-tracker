import pytest
import pathlib


import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parents[2] / "src"))


def test_meetings_table_schema(monkeypatch, tmp_path):
    """Verify meetings table schema and foreign key after schema init."""
    import crm.config as cfg

    # redirect DB to temp path
    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "test.db")
    # import after monkeypatch so get_db uses new path
    from crm.db import get_db

    conn = get_db()
    # columns
    rows = conn.execute("PRAGMA table_info('meetings')").fetchall()
    col_names = {row[1] for row in rows}
    assert col_names == {"id", "job_id", "meeting_date", "title", "notes"}
    # foreign key to jobs.id
    fks = conn.execute("PRAGMA foreign_key_list('meetings')").fetchall()
    assert any(fk[2] == "jobs" and fk[3] == "job_id" for fk in fks)
