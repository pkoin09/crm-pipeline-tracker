"""Database connection and schema initialization."""

import logging
import shutil
import time

import duckdb

import crm_core.config as cfg
from crm_core.invoice_numbers import NUMBER_LOCK, ensure_invoice_numbers

log = logging.getLogger(__name__)


class CRMDBLockedError(Exception):
    """The CRM database is locked by another CRM process for longer than the
    retry window (:data:`LOCK_WAIT_SECONDS`).

    Raised from :func:`get_db` instead of letting the raw
    ``duckdb.IOException (Conflicting lock)`` traceback surface, so the CLI can
    print a calm, actionable message. A read-only path was deliberately *not*
    added — on this DuckDB build a read-only open fails instantly against a
    held write lock and a held read-only open blocks writers with a hard
    ``ConnectionException`` (no retry), so it would make multi-terminal
    behavior worse. See docs/design-notes.md#database-lock-handling.
    """


# DuckDB takes an exclusive lock on the database file per connection. When two
# commands (or two terminals) touch the DB at once this raises an
# ``IOException: Conflicting lock is held ...``. We retry briefly so a transient
# race doesn't become a hard error; only a genuinely long-lived connection in
# another session would still need that session to be closed.
LOCK_WAIT_SECONDS: float = 5.0
LOCK_POLL_SECONDS: float = 0.1

SCHEMA_SQL = """
-- A user (client) profile. ``name`` + ``city`` is the disambiguation key that
-- lets two "Jane Doe"s from different cities coexist as distinct users, each
-- with their own jobs, invoices, and contact details. Full address fields live
-- here so invoice PDFs can render a proper To: block. See
-- docs/design-notes.md#client-profiles-and-same-name-clients.
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name VARCHAR NOT NULL,
    city VARCHAR,
    state VARCHAR,
    country VARCHAR DEFAULT 'USA',
    address VARCHAR,
    postal_code VARCHAR,
    email VARCHAR,
    phone VARCHAR,
    contact VARCHAR,
    created_at DATE DEFAULT CURRENT_DATE
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    client VARCHAR,
    user_id INTEGER REFERENCES users(id),
    title VARCHAR,
    url VARCHAR,
    pay VARCHAR,
    status VARCHAR DEFAULT 'APPLIED',
    applied_date DATE DEFAULT CURRENT_DATE,
    follow_up_date DATE,
    proposed_date DATE,
    contract_date DATE,
    invoice_date DATE,
    paid_date DATE,
    folder_path VARCHAR
);
-- An invoice is a single living *document* for a job (one billing artefact).
-- ``seq`` is the job's Nth document, not an installment. What the client owes
-- lives in ``invoice_schedule`` (the commitment); what they've paid lives in
-- ``invoice_payments`` (the receipts ledger). Replaces the flat v2 row where
-- each installment was its own invoice row — see
-- docs/design-notes.md#invoices-one-living-document-per-bill. Full payment is a degenerate 1-row schedule.
CREATE TABLE IF NOT EXISTS invoices (
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    seq INTEGER NOT NULL,
    doc_date DATE DEFAULT CURRENT_DATE,
    memo TEXT,
    folder_path VARCHAR,
    PRIMARY KEY (job_id, seq)
);
-- "Payments due" side: one row per scheduled due milestone within a document.
-- ``line`` is 1..N. Amounts here sum to the memo/total stated on the document;
-- that invariant is checked in code, not by a DB constraint.
CREATE TABLE IF NOT EXISTS invoice_schedule (
    job_id INTEGER NOT NULL,
    seq INTEGER NOT NULL,
    line INTEGER NOT NULL,
    due_date DATE NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (job_id, seq, line),
    FOREIGN KEY (job_id, seq) REFERENCES invoices(job_id, seq)
);
-- "Payments made" side — the ledger. Each row is one receipt (or adjustment).
-- ``line`` links to a schedule row when the payment is "against" a specific due
-- milestone; NULL = a payment/adjustment against the document at large (refunds,
-- overpayments). **Refunds are negative-amount rows.** Status views (PAID /
-- OVERDUE / PARTIAL) are *derived* from this ledger vs the schedule, never stored
-- as columns. id is drawn from seq_event_id (no separate sequence needed).
CREATE TABLE IF NOT EXISTS invoice_payments (
    id BIGINT PRIMARY KEY,
    job_id INTEGER NOT NULL,
    seq INTEGER NOT NULL,
    line INTEGER,
    amount DECIMAL(10,2) NOT NULL,
    paid_date DATE NOT NULL,
    notes TEXT,
    FOREIGN KEY (job_id, seq) REFERENCES invoices(job_id, seq)
);
CREATE TABLE IF NOT EXISTS meetings (
    id INTEGER PRIMARY KEY,
    job_id INTEGER REFERENCES jobs(id),
    meeting_date DATE,
    meeting_time TIME,
    title VARCHAR,
    notes TEXT
);
CREATE TABLE IF NOT EXISTS job_events (
    id BIGINT PRIMARY KEY,
    job_id INTEGER REFERENCES jobs(id),
    kind VARCHAR,
    doc_path VARCHAR,
    occurred_at TIMESTAMP,
    notes TEXT
);
CREATE SEQUENCE IF NOT EXISTS seq_job_id START 1;
CREATE SEQUENCE IF NOT EXISTS seq_meeting_id START 1;
CREATE SEQUENCE IF NOT EXISTS seq_event_id START 1;
CREATE SEQUENCE IF NOT EXISTS seq_user_id START 1;
"""


def _schema_meta_table(conn: duckdb.DuckDBPyConnection) -> bool:
    """Return True if the database already has our schema_meta bookkeeping."""
    return conn.execute(
        "SELECT COUNT(*) FROM information_schema.tables "
        "WHERE table_name = 'schema_meta'"
    ).fetchone()[0] > 0


def _record_schema_version(conn: duckdb.DuckDBPyConnection) -> None:
    """Create/replace the schema_meta singleton row with the current version."""
    conn.execute("CREATE TABLE IF NOT EXISTS schema_meta (version INTEGER)")
    conn.execute("DELETE FROM schema_meta")
    conn.execute("INSERT INTO schema_meta VALUES (?)", [cfg.SCHEMA_VERSION])


def _current_schema_version(conn: duckdb.DuckDBPyConnection) -> int | None:
    """The recorded schema version of an existing database, or None if fresh."""
    if not _schema_meta_table(conn):
        return None
    row = conn.execute("SELECT version FROM schema_meta").fetchone()
    return row[0] if row else None


def _migrate_if_needed(conn: duckdb.DuckDBPyConnection) -> duckdb.DuckDBPyConnection:
    """Detect a schema-version mismatch and recover by backup + fresh schema.

    DuckDB has "ALTER TABLE" but no general migration tooling here, and several
    schema changes (e.g. invoices moving to a per-job composite key) can't be
    satisfied by old data. Rather than silently keeping a stale layout or
    destroying data without a trace, we back up the old file and re-create the
    schema fresh when the stored version is an *older* number than
    :data:`SCHEMA_VERSION`.

    A fresh DB (version is ``None`` — no ``schema_meta`` yet) is created in place
    and stamped quietly. Returns the (possibly new) connection.
    """
    version = _current_schema_version(conn)
    if version == cfg.SCHEMA_VERSION:
        return conn  # up to date
    if version is None:
        # Brand-new database: just stamp it and run the schema on this connection.
        conn.execute(SCHEMA_SQL)
        _record_schema_version(conn)
        return conn
    # Older schema than current: breaking change. Back up and recreate fresh.
    conn.close()
    db_path = cfg.db_path()
    backup = db_path.with_suffix(db_path.suffix + ".bak")
    shutil.copy2(db_path, backup)
    db_path.unlink()
    log.warning(
        "Schema version mismatch (have=%s, want=%s). Backed up old DB to %s "
        "and recreating the schema fresh. Your data is in the backup.",
        version,
        cfg.SCHEMA_VERSION,
        backup,
    )
    new_conn = duckdb.connect(str(db_path))
    new_conn.execute(SCHEMA_SQL)
    _record_schema_version(new_conn)
    return new_conn


def get_db() -> duckdb.DuckDBPyConnection:
    """Open a read-write DuckDB connection and ensure the schema exists.

    If the existing database was written under an older :data:`SCHEMA_VERSION`,
    it is backed up to ``data/crm.db.bak`` and the schema is recreated fresh
    (see :func:`_migrate_if_needed`); a brand-new database is created in place.

    Retries for up to :data:`LOCK_WAIT_SECONDS` when the database file is
    momentarily locked by another process (e.g. a command running in another
    terminal), so a brief overlap doesn't surface as an error.
    """
    db_path = cfg.db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + LOCK_WAIT_SECONDS
    while True:
        try:
            conn = duckdb.connect(str(db_path))
            with NUMBER_LOCK:
                conn = _migrate_if_needed(conn)
                ensure_invoice_numbers(conn)
            log.debug("Connected to database at %s", db_path)
            return conn
        except duckdb.IOException as exc:
            if "Conflicting lock" not in str(exc):
                raise  # not a lock — let it propagate
            if time.monotonic() < deadline:
                log.debug("DB locked, retrying in %.2fs", LOCK_POLL_SECONDS)
                time.sleep(LOCK_POLL_SECONDS)
                continue
            # Retry window exhausted: surface a calm, actionable error rather
            # than a raw duckdb.IOException traceback.
            log.warning("DB still locked after %.0fs — giving up", LOCK_WAIT_SECONDS)
            raise CRMDBLockedError(
                f"the CRM database ({cfg.DB_PATH}) is locked by another CRM "
                f"process. Close it (or wait for it to finish) and retry. "
                f"Tried for {LOCK_WAIT_SECONDS:g}s."
            ) from exc
