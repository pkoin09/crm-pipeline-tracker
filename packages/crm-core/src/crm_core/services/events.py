"""Append-only lifecycle event log.

Every milestone in a job's life — status change, proposal/contract/invoice
generated, payment, meeting — is recorded as a row in ``job_events``. This is
the source of truth for "what happened and when"; ``jobs`` carries a
denormalised projection (current status + milestone dates) for fast listing.

See ``docs/design-notes.md#job-history-event-log-plus-a-fast-projection`` for the rationale.
"""

import logging
from datetime import datetime

from crm_core.db import get_db

log = logging.getLogger(__name__)


def log_event(
    job_id: int,
    kind: str,
    doc_path: str | None = None,
    notes: str | None = None,
    occurred_at: datetime | None = None,
) -> int:
    """Append a lifecycle event for ``job_id`` and return the new event id.

    ``kind`` is a short uppercase tag, e.g. ``PROPOSED``, ``CONTRACTED``,
    ``INVOICED``, ``PAID``, ``STATUS_CHANGED``, ``MEETING``. ``doc_path`` is the
    filesystem path of any generated document (proposal/contract/invoice PDF),
    so the timeline can link back to the artefact. ``occurred_at`` defaults to
    now; pass explicitly only when backdating a historical event.
    """
    conn = get_db()
    event_id = conn.execute("SELECT nextval('seq_event_id')").fetchone()[0]
    conn.execute(
        "INSERT INTO job_events (id, job_id, kind, doc_path, occurred_at, notes) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            event_id,
            job_id,
            kind.upper(),
            doc_path,
            occurred_at or datetime.now(),
            notes,
        ],
    )
    log.debug("Logged event #%s: job=%s kind=%s", event_id, job_id, kind)
    return event_id


def list_events(job_id: int) -> list[tuple]:
    """Return all events for ``job_id`` ordered oldest → newest.

    Each row is ``(id, kind, doc_path, occurred_at, notes)``.
    """
    conn = get_db()
    return conn.execute(
        "SELECT id, kind, doc_path, occurred_at, notes "
        "FROM job_events WHERE job_id = ? ORDER BY occurred_at, id",
        [job_id],
    ).fetchall()


class EventService:
    """Service class for event operations."""

    def __init__(self, db=None):
        self.db = db

    def list_events(self, job_id: int) -> list:
        return list_events(job_id)

    def log_event(
        self,
        job_id: int,
        kind: str,
        doc_path: str | None = None,
        notes: str | None = None,
    ) -> int:
        return log_event(job_id, kind, doc_path, notes)
