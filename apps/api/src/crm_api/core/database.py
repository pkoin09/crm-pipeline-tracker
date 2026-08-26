"""Database connection management for FastAPI."""

from contextlib import contextmanager
from pathlib import Path
from duckdb import DuckDBPyConnection, connect

from crm_api.core.config import settings
from crm_core.config import ensure_dirs, STATE_DIR
from crm_core.db import _migrate_if_needed, SCHEMA_SQL
import logging

log = logging.getLogger(__name__)


def get_db_path() -> Path:
    """Get the database file path."""
    if settings.CRM_STATE_DIR:
        return Path(settings.CRM_STATE_DIR) / "data" / "crm.db"
    return STATE_DIR / "data" / "crm.db"


@contextmanager
def get_db_connection() -> DuckDBPyConnection:
    """Get a database connection (context manager)."""
    db_path = get_db_path()
    ensure_dirs()
    conn = connect(str(db_path))
    conn = _migrate_if_needed(conn)
    try:
        yield conn
    finally:
        conn.close()


# FastAPI dependency
def get_db() -> DuckDBPyConnection:
    """FastAPI dependency for database connection."""
    db_path = get_db_path()
    ensure_dirs()
    conn = connect(str(db_path))
    conn = _migrate_if_needed(conn)
    try:
        yield conn
    finally:
        conn.close()