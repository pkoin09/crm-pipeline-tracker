"""DuckDB lock-exhaustion UX: a retry window that runs out raises a calm,
actionable error rather than a raw ``duckdb.IOException`` traceback — and the
CLI catches it for a one-line message + exit 1.

Note this deliberately does *not* add a read_only=True path: on this DuckDB build
a read-only open fails instantly against a held write lock, and a held read-only
connection blocks writers with a hard ``ConnectionException`` (no retry), so
making read commands read-only would make multi-terminal behavior *worse*.
"""

import duckdb
import pytest

from crm_core.db import CRMDBLockedError, get_db


def test_lock_exhaustion_raises_calm_error(monkeypatch, tmp_path):
    """A held lock past the retry window raises CRMDBLockedError, not IOException."""
    import crm_core.db as db
    import crm_core.config as cfg

    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "locked.db")
    # Shrink the retry window so the test is instant, not a real 5s wait.
    monkeypatch.setattr(db, "LOCK_WAIT_SECONDS", 0.0)
    monkeypatch.setattr(db, "LOCK_POLL_SECONDS", 0.0)

    def _always_locked(_path):
        raise duckdb.IOException("Conflicting lock. Failed to lock " + str(_path))

    monkeypatch.setattr(duckdb, "connect", _always_locked)

    with pytest.raises(CRMDBLockedError) as ei:
        get_db()
    assert "locked by another CRM process" in str(ei.value)
    assert "retry" in str(ei.value).lower()


def test_non_lock_ioexception_still_propagates(monkeypatch, tmp_path):
    """An IOException that isn't a lock isn't swallowed — it propagates as-is."""
    import crm_core.db as db
    import crm_core.config as cfg

    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "ioerr.db")
    monkeypatch.setattr(db, "LOCK_WAIT_SECONDS", 0.0)
    monkeypatch.setattr(duckdb, "connect", lambda _p: (_ for _ in ()).throw(
        duckdb.IOException("some other I/O failure")))

    with pytest.raises(duckdb.IOException) as ei:
        get_db()
    assert "Conflicting lock" not in str(ei.value)


def test_cli_catches_locked_error(monkeypatch):
    """`crm` main() turns a CRMDBLockedError into a calm message + exit 1."""
    from crm_core import cli

    def _boom(*a, **k):
        raise CRMDBLockedError("the CRM database is locked by another CRM process.")

    # Replace the Typer app with a bare callable that raises, so main() exercises
    # its catch block. (Patching ``app.__call__`` is a no-op — ``obj()`` resolves
    # ``__call__`` on the *type*, not the instance.)
    monkeypatch.setattr(cli, "app", _boom)
    monkeypatch.setattr(cli, "setup_logging", lambda: None)  # don't touch real handlers

    with pytest.raises(SystemExit) as ei:
        cli.main()
    assert ei.value.code == 1
