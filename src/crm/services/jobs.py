"""Job business logic."""

import json
import logging
import os
from datetime import datetime, timedelta

from crm.config import FOLLOWUP_DAYS, JOBS_DIR
from crm.db import get_db
from crm.models import Job, JobStatus, suggested_next_job_statuses
from crm.utils import clean_amount

log = logging.getLogger(__name__)

_JOB_COLUMNS = (
    "id, client, title, url, pay, status, applied_date, "
    "follow_up_date, folder_path"
)


def get_job(job_id: int) -> Job | None:
    """Fetch a single job by id, or None."""
    conn = get_db()
    row = conn.execute(
        f"SELECT {_JOB_COLUMNS} FROM jobs WHERE id = ?", [job_id]
    ).fetchone()
    return Job(*row) if row else None


def add_job(
    client: str,
    title: str,
    url: str = "",
    pay: str = "",
    status: str = JobStatus.APPLIED.value,
) -> tuple[int, str]:
    """Create a job, its folder, info.json, and DB row.

    Returns (job_id, folder_path).
    """
    conn = get_db()
    pay = clean_amount(pay)
    job_id = conn.execute("SELECT nextval('seq_job_id')").fetchone()[0]
    folder_name = f"{job_id:03d}_{client.lower().replace(' ', '_')}"
    folder_path = os.path.join(JOBS_DIR.name, folder_name)
    os.makedirs(folder_path, exist_ok=True)

    applied = datetime.now().date()
    follow_up = applied + timedelta(days=FOLLOWUP_DAYS)

    conn.execute(
        "INSERT INTO jobs (id, client, title, url, pay, status, "
        "follow_up_date, folder_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (job_id, client, title, url, pay, status, follow_up, folder_path),
    )

    info = {
        "id": job_id,
        "client": client,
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

    log.info("Added job #%s (%s) for %s", job_id, title, client)
    return job_id, folder_path


def list_jobs(status: str) -> list[Job]:
    """List jobs matching the given status (matched case-insensitively)."""
    conn = get_db()
    rows = conn.execute(
        f"SELECT {_JOB_COLUMNS} FROM jobs WHERE status = ?",
        [status.upper()],
    ).fetchall()
    return [Job(*r) for r in rows]


def update_job_status(job_id: int, new_status: str) -> bool:
    """Advance a job's status.

    Accepts canonical statuses (APPLIED/ACTIVE/COMPLETED/PAID/DENIED) and
    free-form values (e.g. "PRO_BONO"). Canonical transitions are logged as
    guidance and never blocked — custom flows always pass through.
    """
    conn = get_db()
    row = conn.execute(
        "SELECT status FROM jobs WHERE id = ?", [job_id]
    ).fetchone()
    if not row:
        log.warning("Status update failed: job #%s not found", job_id)
        return False

    old_status = row[0]
    new_up = new_status.upper()
    known = {s.value for s in JobStatus}

    if old_status in known and new_up in known:
        allowed = suggested_next_job_statuses(old_status)
        if new_up in allowed:
            log.info("Job #%s: %s -> %s", job_id, old_status, new_up)
        else:
            log.warning(
                "Job #%s: %s -> %s is unusual but allowed (custom flows OK)",
                job_id, old_status, new_up,
            )
    else:
        log.info("Job #%s -> %s (custom)", job_id, new_up)

    conn.execute(
        "UPDATE jobs SET status = ? WHERE id = ?", [new_up, job_id]
    )
    return True
