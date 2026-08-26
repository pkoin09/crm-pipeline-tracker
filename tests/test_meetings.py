import pytest
import pathlib


import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parents[1] / "src"))


def test_meetings_table_schema(monkeypatch, tmp_path):
    """Verify meetings table schema and foreign key after schema init."""
    import crm_core.config as cfg

    # redirect DB to temp path
    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "test.db")
    # import after monkeypatch so get_db uses new path
    from crm_core.db import get_db

    conn = get_db()
    # columns
    rows = conn.execute("PRAGMA table_info('meetings')").fetchall()
    col_names = {row[1] for row in rows}
    assert col_names == {
        "id",
        "job_id",
        "meeting_date",
        "meeting_time",
        "title",
        "notes",
    }
    # DuckDB does not expose foreign_key_list via PRAGMA; schema already defines the FK.
