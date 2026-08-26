"""Meeting business logic."""

import logging
from datetime import datetime
from typing import List, Optional

import duckdb

from crm_core.db import get_db
from crm_core.models import Meeting
from crm_core.services.events import log_event
from crm_core.utils import parse_date

log = logging.getLogger(__name__)


def _format_time(t: str) -> str:
    """Normalize common time strings (e.g., "4:30pm", "16:30") to HH:MM:SS for DuckDB."""
    cleaned = t.strip().lower().replace(" ", "")
    for fmt in ("%I:%M%p", "%H:%M", "%H:%M:%S"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.time().strftime("%H:%M:%S")
        except ValueError:
            continue
    raise ValueError(f"Invalid time format: {t}")


def add_meeting(
    job_id: int,
    meeting_date: str,
    meeting_time: str,
    title: str,
    notes: str = "",
    description: str | None = None,
) -> Meeting:
    """Insert a meeting linked to a job.

    ``meeting_date`` may be an ISO date string (YYYY-MM-DD) or any format
    DuckDB can coerce to ``DATE``.
    Returns the created :class:`Meeting` instance.
    """
    conn = get_db()
    # generate new id
    meeting_id = conn.execute("SELECT nextval('seq_meeting_id')").fetchone()[0]
    log.debug(
        "add_meeting: job=%s date=%s time=%s title=%s id=%s",
        job_id,
        meeting_date,
        meeting_time,
        title,
        meeting_id,
    )
    normalized_time = _format_time(meeting_time)
    # Normalize the date here rather than relying on DuckDB's CAST, which reads
    # "9/1/24" as year 0009. See utils.parse_date / TODO-A.
    normalized_date = parse_date(meeting_date)
    conn.execute(
        "INSERT INTO meetings (id, job_id, meeting_date, meeting_time, title, notes) VALUES (?, ?, ?, ?, ?, ?)",
        [meeting_id, job_id, normalized_date, normalized_time, title, notes],
    )
    # Record the meeting as a lifecycle event (notes carry the time + title).
    log_event(job_id, "MEETING", notes=f"{title}: {meeting_time}")
    # DuckDB returns DATE objects for date columns; ensure type consistency
    # Retrieve the row to construct Meeting dataclass
    row = conn.execute(
        "SELECT id, job_id, meeting_date, meeting_time, title, notes FROM meetings WHERE id = ?",
        [meeting_id],
    ).fetchone()
    meeting = Meeting(*row)
    meeting.description = description
    return meeting


def list_meetings(job_id: Optional[int] = None) -> List[Meeting]:
    """List meetings, optionally filtered by job id.

    If ``job_id`` is None, all meetings are returned; otherwise only those
    whose ``job_id`` matches.
    """
    conn = get_db()
    if job_id is None:
        rows = conn.execute(
            "SELECT id, job_id, meeting_date, meeting_time, title, notes FROM meetings ORDER BY meeting_date, meeting_time"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, job_id, meeting_date, meeting_time, title, notes FROM meetings WHERE job_id = ? ORDER BY meeting_date, meeting_time",
            [job_id],
        ).fetchall()
    return [Meeting(*row) for row in rows]


class MeetingService:
    """Service class for meeting operations."""

    def list_meetings(self, job_id: int | None = None) -> list:
        return list_meetings(job_id)

    def create_meeting(
        self,
        job_id: int,
        meeting_date: str,
        meeting_time: str,
        title: str,
        notes: str = "",
        description: str | None = None,
    ):
        return add_meeting(job_id, meeting_date, meeting_time, title, notes, description)

    def get_meeting(self, meeting_id: int):
        from crm_core.db import get_db
        conn = get_db()
        row = conn.execute(
            "SELECT id, job_id, meeting_date, meeting_time, title, notes FROM meetings WHERE id = ?",
            [meeting_id]
        ).fetchone()
        return Meeting(*row) if row else None

    def update_meeting(self, meeting_id: int, **kwargs):
        from crm_core.db import get_db
        conn = get_db()
        updates = []
        params = []
        for k, v in kwargs.items():
            if k in ("meeting_date", "meeting_time", "title", "notes"):
                updates.append(f"{k} = ?")
                params.append(v)
        if updates:
            params.append(meeting_id)
            conn.execute(f"UPDATE meetings SET {', '.join(updates)} WHERE id = ?", params)
        return self.get_meeting(meeting_id)

    def delete_meeting(self, meeting_id: int):
        from crm_core.db import get_db
        conn = get_db()
        conn.execute("DELETE FROM meetings WHERE id = ?", [meeting_id])
        return True
