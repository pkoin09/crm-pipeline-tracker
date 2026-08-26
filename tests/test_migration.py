"""Schema migration guard: backup + fresh schema on version mismatch.

Covers current-context.md D1/D2 migration: an old-schema crm.db (version 1,
with the global single-column invoices id) is backed up to ``crm.db.bak`` and
recreated fresh with the current schema (composite-key invoices, job_events,
milestone date columns). A fresh DB is created quietly with no spurious backup.
"""

from pathlib import Path

import duckdb

import crm_core.config as cfg
from crm_core.config import SCHEMA_VERSION


def _make_old_schema_db(path: Path) -> None:
    """Write a v1 database with the pre-D1 invoices shape + a job row."""
    c = duckdb.connect(str(path))
    c.execute("CREATE TABLE jobs(id INTEGER PRIMARY KEY, client VARCHAR, status VARCHAR)")
    c.execute(
        "CREATE TABLE invoices("
        "id INTEGER PRIMARY KEY, job_id INTEGER, amount DECIMAL(10,2), "
        "status VARCHAR, due_date DATE, paid_date DATE)"
    )
    c.execute("CREATE TABLE schema_meta(version INTEGER)")
    c.execute("INSERT INTO schema_meta VALUES (1)")
    c.execute("INSERT INTO jobs VALUES (1, 'OldClient', 'APPLIED')")
    c.close()


def test_old_schema_is_backed_up_and_recreated(monkeypatch, tmp_path):
    # Use default filename crm.db to match cfg.db_path()
    db_path = tmp_path / "state" / "data" / "crm.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    _make_old_schema_db(db_path)
    assert db_path.exists()

    monkeypatch.setenv("CRM_STATE_DIR", str(tmp_path / "state"))
    # Need to reload config module to pick up new env
    import importlib
    import crm_core.config as cfg
    importlib.reload(cfg)
    import crm_core.db as db_module
    importlib.reload(db_module)

    conn = db_module.get_db()

    # Fresh schema stamped to the current version.
    assert conn.execute("SELECT version FROM schema_meta").fetchone()[0] == SCHEMA_VERSION
    # The old DB was backed up.
    assert db_path.with_suffix(db_path.suffix + ".bak").exists()
    # The old data is gone (recreated fresh — old job didn't survive).
    assert conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0
    # The invoices table is the v3 document shape — (job_id, seq) doc key, no
    # amount/status/due_date/paid_date (those moved to invoice_schedule +
    # invoice_payments). Old `id` gone; `seq` retained but now means "doc seq".
    cols = {row[1] for row in conn.execute("PRAGMA table_info('invoices')").fetchall()}
    assert "seq" in cols
    assert "id" not in cols
    assert {"job_id", "seq", "doc_date", "memo", "folder_path"} <= cols
    assert "amount" not in cols   # moved to invoice_schedule
    assert "status" not in cols   # now derived, not stored
    # The two new child tables exist.
    for tbl in ("invoice_schedule", "invoice_payments"):
        assert conn.execute(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?",
            [tbl],
        ).fetchone()[0] == 1
    # job_events still exists in the recreated schema.
    assert conn.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'job_events'"
    ).fetchone()[0] == 1


def test_fresh_db_is_quiet_no_spurious_backup(tmp_path, monkeypatch):
    """A brand-new DB should NOT treat itself as a mismatch (no backup of nothing)."""
    import logging

    db_path = tmp_path / "state" / "data" / "test2.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("CRM_STATE_DIR", str(tmp_path / "state"))
    import importlib
    import crm_core.config as cfg
    importlib.reload(cfg)
    import crm_core.db as db_module
    importlib.reload(db_module)

    records: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = records.append
    log = logging.getLogger("crm.db")
    log.addHandler(handler)
    try:
        conn = db_module.get_db()
    finally:
        log.removeHandler(handler)

    # Stamped to current version.
    assert conn.execute("SELECT version FROM schema_meta").fetchone()[0] == SCHEMA_VERSION
    # No backup file created from nothing.
    assert not db_path.with_suffix(db_path.suffix + ".bak").exists()
    # No warning was emitted about a "mismatch".
    assert not any(r.levelno >= logging.WARNING for r in records)
