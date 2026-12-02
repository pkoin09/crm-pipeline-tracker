"""API and CLI share the core database path and connection handling."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from duckdb import DuckDBPyConnection
from crm_core import config
from crm_core.db import get_db as open_db


def get_db_path() -> Path:
    return config.db_path()


@contextmanager
def get_db_connection() -> Iterator[DuckDBPyConnection]:
    conn = open_db()
    try:
        yield conn
    finally:
        conn.close()


def get_db() -> Iterator[DuckDBPyConnection]:
    with get_db_connection() as conn:
        yield conn
