"""Database connection and schema initialization."""

import logging
import time

import duckdb

from crm.config import DB_PATH

log = logging.getLogger(__name__)

# DuckDB takes an exclusive lock on the database file per connection. When two
# commands (or two terminals) touch the DB at once this raises an
# ``IOException: Conflicting lock is held ...``. We retry briefly so a transient
# race doesn't become a hard error; only a genuinely long-lived connection in
# another session would still need that session to be closed.
LOCK_WAIT_SECONDS: float = 5.0
LOCK_POLL_SECONDS: float = 0.1

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    client VARCHAR,
    title VARCHAR,
    url VARCHAR,
    pay VARCHAR,
    status VARCHAR DEFAULT 'APPLIED',
    applied_date DATE DEFAULT CURRENT_DATE,
    follow_up_date DATE,
    folder_path VARCHAR
);
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY,
    job_id INTEGER REFERENCES jobs(id),
    amount DECIMAL(10,2),
    status VARCHAR DEFAULT 'SENT',
    due_date DATE,
    paid_date DATE
);
CREATE SEQUENCE IF NOT EXISTS seq_job_id START 1;
CREATE SEQUENCE IF NOT EXISTS seq_invoice_id START 1;
CREATE SEQUENCE IF NOT EXISTS seq_meeting_id START 1;
CREATE TABLE IF NOT EXISTS meetings (
    id INTEGER PRIMARY KEY,
    job_id INTEGER REFERENCES jobs(id),
    meeting_date DATE,
    title VARCHAR,
    notes TEXT
);
"""


def get_db() -> duckdb.DuckDBPyConnection:
    """Open a read-write DuckDB connection and ensure the schema exists.

    Retries for up to :data:`LOCK_WAIT_SECONDS` when the database file is
    momentarily locked by another process (e.g. a command running in another
    terminal), so a brief overlap doesn't surface as an error.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + LOCK_WAIT_SECONDS
    while True:
        try:
            conn = duckdb.connect(str(DB_PATH))
            conn.execute(SCHEMA_SQL)
            log.debug("Connected to database at %s", DB_PATH)
            return conn
        except duckdb.IOException as exc:
            if "Conflicting lock" in str(exc) and time.monotonic() < deadline:
                log.debug("DB locked, retrying in %.2fs", LOCK_POLL_SECONDS)
                time.sleep(LOCK_POLL_SECONDS)
                continue
            raise
