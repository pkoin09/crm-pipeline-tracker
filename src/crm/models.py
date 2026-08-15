"""Domain models: dataclasses, enums, and constants."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


@dataclass
class Job:
    id: int
    client: str
    title: str
    url: str
    pay: str
    status: str
    applied_date: date
    follow_up_date: date | None
    proposed_date: date | None
    contract_date: date | None
    invoice_date: date | None
    paid_date: date | None
    folder_path: str | None


@dataclass
class Invoice:
    job_id: int
    seq: int
    client: str
    amount: Decimal
    status: str
    due_date: date | None
    paid_date: date | None


@dataclass
class Meeting:
    id: int
    job_id: int
    meeting_date: date | None
    meeting_time: str | None  # stored as TIME in DuckDB; keep as string for simplicity
    title: str
    notes: str | None
    description: str | None = None


class JobStatus(str, Enum):
    """Canonical job statuses (free-form values are still accepted).

    Recommended pipeline:
        APPLIED -> PROPOSED -> ACCEPTED -> COMPLETED -> INVOICED -> PAID
        (any step may be skipped or overridden; DENIED aborts the pipeline)
    """

    APPLIED = "APPLIED"
    PROPOSED = "PROPOSED"
    ACCEPTED = "ACCEPTED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    INVOICED = "INVOICED"
    PAID = "PAID"
    DENIED = "DENIED"


class InvoiceStatus(str, Enum):
    """Canonical invoice statuses.

    Installments are modelled as multiple invoices per job (each SENT -> PAID)
    rather than a PARTIAL state, so a job can be "fully paid but not done".
    """

    SENT = "SENT"
    PAID = "PAID"
    OVERDUE = "OVERDUE"
    PARTIAL = "PARTIAL"


# ---------------------------------------------------------------------------
# Status guidance (non-enforced)
# ---------------------------------------------------------------------------
# The CLI accepts free-form statuses (e.g. "PRO_BONO"); the canonical members
# above are the recommended default flow. These transitions are advisory only:
# custom statuses always pass through unchanged.
_ALLOWED_JOB_TRANSITIONS: dict[str, set[str]] = {
    JobStatus.APPLIED.value: {
        JobStatus.PROPOSED.value,
        JobStatus.DENIED.value,
    },
    JobStatus.PROPOSED.value: {
        JobStatus.ACCEPTED.value,
        JobStatus.DENIED.value,
    },
    JobStatus.ACCEPTED.value: {
        JobStatus.COMPLETED.value,
        JobStatus.INVOICED.value,
        JobStatus.DENIED.value,
    },
    # ACTIVE kept for backward compatibility — not part of the recommended pipeline.
    JobStatus.ACTIVE.value: {
        JobStatus.COMPLETED.value,
        JobStatus.DENIED.value,
        JobStatus.PAID.value,
    },
    JobStatus.COMPLETED.value: {
        JobStatus.INVOICED.value,
        JobStatus.PAID.value,
        JobStatus.DENIED.value,
    },
    JobStatus.INVOICED.value: {JobStatus.PAID.value, JobStatus.DENIED.value},
    JobStatus.PAID.value: set(),
    JobStatus.DENIED.value: set(),
}


def suggested_next_job_statuses(current: str | JobStatus | None) -> set[str]:
    """Canonical statuses that make sense following ``current``.

    Returns an empty set when ``current`` is unknown/None — which also signals
    "any transition is permitted" (the custom/free-form case).
    """
    if current is None:
        return set()
    return set(_ALLOWED_JOB_TRANSITIONS.get(str(current).upper(), set()))
