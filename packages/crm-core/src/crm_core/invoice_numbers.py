"""Permanent public invoice numbers, independent of internal job/sequence keys."""

from threading import RLock

NUMBER_LOCK = RLock()


def assign_invoice_number(conn, job_id, seq, issued):
    existing = conn.execute(
        "SELECT number FROM invoice_numbers WHERE job_id=? AND seq=?", [job_id, seq]
    ).fetchone()
    if existing:
        return existing[0]
    prefix = f"INV-{issued:%y%m%d}-"
    ordinal = conn.execute(
        "SELECT COALESCE(MAX(ordinal), 0) + 1 FROM invoice_numbers WHERE prefix=?", [prefix]
    ).fetchone()[0]
    number = f"{prefix}{ordinal:03d}"
    conn.execute(
        "INSERT INTO invoice_numbers VALUES (?, ?, ?, ?, ?)",
        [job_id, seq, prefix, ordinal, number],
    )
    return number


def ensure_invoice_numbers(conn):
    """Add numbering without changing the existing schema version or invoice keys.

    Keep allocated numbers even if an invoice is removed, so numbers are not reused.
    Existing invoices receive numbers in issue-date/job/sequence order.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS invoice_numbers (
            job_id INTEGER NOT NULL,
            seq INTEGER NOT NULL,
            prefix VARCHAR NOT NULL,
            ordinal INTEGER NOT NULL,
            number VARCHAR UNIQUE NOT NULL,
            PRIMARY KEY (job_id, seq),
            UNIQUE (prefix, ordinal)
        )
    """)
    missing = conn.execute("""
        SELECT i.job_id, i.seq, i.doc_date FROM invoices i
        LEFT JOIN invoice_numbers n ON n.job_id=i.job_id AND n.seq=i.seq
        WHERE n.number IS NULL ORDER BY i.doc_date, i.job_id, i.seq
    """).fetchall()
    if not missing:
        return
    conn.execute("BEGIN TRANSACTION")
    try:
        for job_id, seq, issued in missing:
            assign_invoice_number(conn, job_id, seq, issued)
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
