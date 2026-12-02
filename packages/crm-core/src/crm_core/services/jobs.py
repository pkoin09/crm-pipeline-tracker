"""Job business logic."""

import json
import logging
import os
import re
from datetime import datetime, timedelta

from crm_core.config import FOLLOWUP_DAYS
import crm_core.config as cfg
from crm_core.db import get_db
from crm_core.models import Job, JobStatus
from crm_core.services.events import log_event
from crm_core.services.users import get_or_create_user, get_user
from crm_core.utils import clean_amount, parse_money

class ClientReassignmentError(ValueError):
    """Changing a job client would invalidate existing document ownership."""


log = logging.getLogger(__name__)

# Joins jobs to users so callers get user_id and city (for same-name
# disambiguation in listings) without a second query. ``client`` on ``jobs``
# stays as the denormalized display name — zero touch on existing display code.
_JOB_COLUMNS = (
    "j.id, COALESCE(u.name, j.client), j.title, j.url, j.pay, j.status, "
    "j.applied_date, j.follow_up_date, j.proposed_date, j.contract_date, "
    "j.invoice_date, j.paid_date, j.folder_path, j.user_id, u.city"
)

# Maps a milestone status to the ``jobs`` column that records *when* it happened.
# Kept as a denormalised projection for fast ``crm ls``; the ``job_events`` log
# is the source of truth/history (see docs/design-notes.md#job-history-event-log-plus-a-fast-projection).
_MILESTONE_DATE_COLUMN = {
    JobStatus.PROPOSED.value: "proposed_date",
    JobStatus.ACCEPTED.value: "contract_date",
    JobStatus.INVOICED.value: "invoice_date",
    JobStatus.PAID.value: "paid_date",
}


def get_job(job_id: int) -> Job | None:
    """Fetch a single job by id, or None.

    LEFT JOINs users to include ``user_id`` and ``city`` for disambiguation.
    """
    conn = get_db()
    row = conn.execute(
        f"SELECT {_JOB_COLUMNS} FROM jobs j LEFT JOIN users u ON j.user_id = u.id "
        "WHERE j.id = ?",
        [job_id],
    ).fetchone()
    return Job(*row) if row else None


class JobRefError(ValueError):
    """A job reference (ID or name) did not resolve to exactly one job."""


def job_label(job: Job) -> str:
    """Human label for a job: ``Jane Doe (Austin) – Portfolio``."""
    client = job.client + (f" ({job.city})" if job.city else "")
    return f"{client} – {job.title}"


def resolve_job(ref: str | int) -> Job:
    """Resolve a job from an ID (``7`` or ``#7``) or a name fragment (``jane``).

    A name fragment matches the client name or job title, ignoring case. When
    several jobs match, a single whole-word match wins (``jane`` → Jane Doe, not
    Janet). Otherwise exactly one match is required; otherwise :class:`JobRefError` explains
    what matched so the caller can retry with an ID.
    """
    text = str(ref).strip().lstrip("#").strip()
    if not text:
        raise JobRefError("Give a job ID or a client/job name.")
    if text.isdigit():
        job = get_job(int(text))
        if job is None:
            raise JobRefError(f"No job #{text}. Run `crm ls` to see jobs.")
        return job
    needle = text.casefold()
    matches = [
        j for j in list_jobs()
        if needle in (j.client or "").casefold() or needle in (j.title or "").casefold()
    ]
    if not matches:
        raise JobRefError(f"No job matches '{text}'. Run `crm ls` to see jobs.")
    if len(matches) > 1:
        # "jane" should pick "Jane Doe" over "Janet Smith": prefer whole-word hits.
        word = re.compile(rf"\b{re.escape(needle)}\b")
        whole = [
            j for j in matches
            if word.search((j.client or "").casefold()) or word.search((j.title or "").casefold())
        ]
        if len(whole) == 1:
            return whole[0]
        matches = whole or matches
    if len(matches) > 1:
        lines = "\n".join(f"  #{j.id}  {job_label(j)}  [{j.status}]" for j in matches)
        raise JobRefError(
            f"{len(matches)} jobs match '{text}':\n{lines}\nUse the job ID instead."
        )
    return matches[0]


def add_job(
    client: str,
    title: str,
    url: str = "",
    pay: str = "",
    status: str = JobStatus.APPLIED.value,
    city: str | None = None,
    user_id: int | None = None,
    new_client: bool = False,
) -> tuple[int, str]:
    """Create a job, its folder, info.json, and DB row.

    ``city`` disambiguates same-named clients: it's passed to
    :func:`get_or_create_user` which reuses an existing (name, city) user or
    creates one. Returns ``(job_id, folder_path)``.
    """
    conn = get_db()
    if str(pay).strip():
        if parse_money(pay) < 0:
            raise ValueError("Job pay cannot be negative")
    pay = clean_amount(pay)
    # Resolve the user (create-or-reuse by name + city). Raises ValueError if
    # city is None and multiple same-named users already exist — the caller
    # should pass --city to disambiguate.
    if not title.strip():
        raise ValueError("Job title cannot be empty")
    if new_client and user_id is not None:
        raise ValueError("Choose an existing client or create a new one, not both")
    if new_client:
        from crm_core.services.users import UserService
        created = UserService(conn).create_user(name=client, city=city)
        user = get_user(created["id"])
    else:
        user = get_user(user_id) if user_id is not None else get_or_create_user(client, city)
    if user is None:
        raise ValueError(f"Client not found: {user_id}")
    client = user.name
    title = title.strip()

    job_id = conn.execute("SELECT nextval('seq_job_id')").fetchone()[0]
    safe_client = re.sub(r"[^\w-]+", "_", client.lower()).strip("_") or "client"
    folder_name = f"{job_id:03d}_{safe_client}"
    # Resolve under JOBS_DIR (which honours CRM_STATE_DIR) rather than just its
    # basename: the old `JOBS_DIR.name` form made the path relative to the CWD,
    # letting test runs leak real job folders into the project tree.
    folder_path = os.path.join(str(cfg.JOBS_DIR), folder_name)
    os.makedirs(folder_path, exist_ok=True)

    applied = datetime.now().date()
    follow_up = applied + timedelta(days=FOLLOWUP_DAYS)

    conn.execute(
        "INSERT INTO jobs (id, client, user_id, title, url, pay, status, "
        "applied_date, follow_up_date, folder_path) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (job_id, client, user.id, title, url, pay, status, applied, follow_up, folder_path),
    )

    info = {
        "id": job_id,
        "client": client,
        "user_id": user.id,
        "city": user.city,
        "title": title,
        "url": url,
        "pay": pay,
        "status": status,
        "applied_date": applied.isoformat(),
        "follow_up_date": follow_up.isoformat(),
        "folder_path": folder_path,
    }
    with open(os.path.join(folder_path, "info.json"), "w") as f:
        json.dump(info, f, indent=2)

    # Record the application as the first lifecycle event.
    log_event(job_id, JobStatus.APPLIED.value, notes=title)
    log.info("Added job #%s (%s) for %s", job_id, title, client)
    return job_id, folder_path


def list_jobs(status: str | None = None, desc: bool = False) -> list[Job]:
    """List jobs, optionally filtered by status (case‑insensitive).

    ``desc=True`` reverses to most-recent-first (by job id desc). The query
    LEFT JOINs users so ``job.city`` is populated for same-name disambiguation
    in the listing.
    """
    conn = get_db()
    order = "DESC" if desc else "ASC"
    if status is None:
        rows = conn.execute(
            f"SELECT {_JOB_COLUMNS} FROM jobs j LEFT JOIN users u ON j.user_id = u.id "
            f"ORDER BY j.id {order}"
        ).fetchall()
    else:
        rows = conn.execute(
            f"SELECT {_JOB_COLUMNS} FROM jobs j LEFT JOIN users u ON j.user_id = u.id "
            f"WHERE j.status = ? ORDER BY j.id {order}",
            [status.upper()],
        ).fetchall()
    return [Job(*r) for r in rows]


def update_job_status(
    job_id: int, new_status: str, doc_path: str | None = None
) -> bool:
    """Advance a job's status and record a lifecycle event.

    Returns ``True`` if a row was updated, ``False`` if the ``job_id`` does not
    exist. Also synchronises the ``info.json`` file in the job's folder. If
    ``new_status`` is a known milestone (PROPOSED/ACCEPTED/INVOICED/PAID), the
    matching milestone date column on ``jobs`` is stamped to today. A
    ``job_events`` row is appended with ``kind = new_status`` (carrying
    ``doc_path`` when a PDF was generated) so the timeline reflects the change.
    """
    new_status = new_status.upper()
    conn = get_db()
    # DuckDB's Python cursor.rowcount is always -1, so we check existence
    # explicitly rather than relying on the UPDATE's affected-row count.
    if not conn.execute("SELECT 1 FROM jobs WHERE id = ?", [job_id]).fetchone():
        log.warning("Status update: job #%s not found", job_id)
        return False

    milestone_col = _MILESTONE_DATE_COLUMN.get(new_status)
    if milestone_col:
        conn.execute(
            f"UPDATE jobs SET status = ?, {milestone_col} = CURRENT_DATE "
            "WHERE id = ?",
            [new_status, job_id],
        )
    else:
        conn.execute(
            "UPDATE jobs SET status = ? WHERE id = ?", [new_status, job_id]
        )

    # Append the lifecycle event (with the artefact's path, if any).
    log_event(job_id, new_status, doc_path=doc_path)

    # Sync JSON file.
    job = get_job(job_id)
    if job and job.folder_path:
        info_path = os.path.join(job.folder_path, "info.json")
        try:
            with open(info_path, "r") as f:
                info = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            info = {}
        info["status"] = new_status
        if milestone_col:
            info[milestone_col] = datetime.now().date().isoformat()
        with open(info_path, "w") as f:
            json.dump(info, f, indent=2)
    return True


class JobService:
    """Service class for job operations."""

    def __init__(self, db=None):
        self.db = db

    def _get_conn(self):
        if self.db is not None:
            return self.db
        from crm_core.db import get_db
        return get_db()

    def get_job(self, job_id: int) -> Job | None:
        return get_job(job_id)

    def create_job(
        self,
        client: str,
        title: str,
        url: str = "",
        pay: str = "",
        city: str | None = None,
        user_id: int | None = None,
    ) -> Job:
        job_id, _ = add_job(client=client, title=title, url=url, pay=pay, city=city, user_id=user_id)
        return get_job(job_id)

    def update_job(self, job_id: int, **kwargs) -> Job | None:
        job = self.get_job(job_id)
        if job is None:
            return None
        updates = {k: v for k, v in kwargs.items() if k in {"title", "url", "pay"}}
        for field in updates:
            if updates[field] is None:
                raise ValueError(f"{field} cannot be null")
        if "title" in updates:
            updates["title"] = updates["title"].strip()
            if not updates["title"]:
                raise ValueError("Job title cannot be empty")
        if "pay" in updates:
            if str(updates["pay"]).strip() and parse_money(updates["pay"]) < 0:
                raise ValueError("Job pay cannot be negative")
            updates["pay"] = clean_amount(updates["pay"])
        if "user_id" in kwargs and kwargs["user_id"] != job.user_id:
            raise ClientReassignmentError("A job's client cannot be changed. Create a new job for a different client.")
        if "client" in kwargs and "user_id" not in kwargs and kwargs["client"] != job.client:
            raise ClientReassignmentError("A job's client cannot be changed. Create a new job for a different client.")
        conn = self._get_conn()
        if updates:
            conn.execute("UPDATE jobs SET " + ", ".join(f"{key} = ?" for key in updates) + " WHERE id = ?", list(updates.values()) + [job_id])
        updated = self.get_job(job_id)
        if updated.folder_path:
            info_path = os.path.join(updated.folder_path, "info.json")
            try:
                with open(info_path) as f:
                    info = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                info = {}
            info.update(updates)
            info["city"] = updated.city
            with open(info_path, "w") as f:
                json.dump(info, f, indent=2)
        return updated

    def list_jobs(self, status: str | None = None, desc: bool = False) -> list[Job]:
        return list_jobs(status=status, desc=desc)

    def transition_job(self, job_id: int, new_status: str) -> bool:
        job = self.get_job(job_id)
        if job and job.status == new_status:
            return True
        return update_job_status(job_id, new_status)

    def soft_delete_job(self, job_id: int) -> bool:
        return self.transition_job(job_id, JobStatus.DENIED.value)

    def get_pipeline_counts(self) -> dict:
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT status, COUNT(*) as count
            FROM jobs
            WHERE status != 'DENIED'
            GROUP BY status
        """).fetchall()
        counts = {row[0]: row[1] for row in rows}
        # Ensure all statuses exist
        for s in ["APPLIED", "PROPOSED", "ACCEPTED", "ACTIVE", "COMPLETED", "INVOICED", "PAID"]:
            counts.setdefault(s, 0)
        return counts
