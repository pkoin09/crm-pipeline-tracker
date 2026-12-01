"""Domain models: dataclasses, enums, and constants."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


@dataclass
class User:
    """A client/user profile. ``name`` + ``city`` disambiguates same-named users.

    Full billing/contact fields (address, email, phone, etc.) live here so a
    single source of truth feeds the invoice To: block and follow-up workflow.
    """

    id: int
    name: str
    city: str | None = None
    state: str | None = None
    country: str | None = "USA"
    address: str | None = None
    postal_code: str | None = None
    email: str | None = None
    phone: str | None = None
    contact: str | None = None
    created_at: date | None = None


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
    user_id: int | None = None
    city: str | None = None


@dataclass
class Invoice:
    """An invoice *document* (one billing artefact per (job_id, seq)).

    The amount owed/paid is no longer columns on this row — see
    :class:`InvoiceScheduleLine` (what's due) and :class:`InvoicePayment`
    (what's been received). ``status`` here is a *derived* view label computed
    by the service from the schedule + ledger, not a stored column; it's kept
    on the dataclass so list rendering can show it.
    """

    job_id: int
    seq: int
    client: str
    doc_date: date | None
    memo: str | None
    folder_path: str | None
    status: str | None = None  # derived: SENT / PAID / PARTIAL / OVERDUE
    total: Decimal | None = None  # derived: SUM(schedule.amount)
    balance: Decimal | None = None  # derived: total - SUM(payments.amount)
    invoice_number: str | None = None
    city: str | None = None  # from users table, for same-name disambiguation


@dataclass
class InvoiceScheduleLine:
    """One "payments due" row of an invoice's schedule."""

    job_id: int
    seq: int
    line: int
    due_date: date
    amount: Decimal


@dataclass
class InvoicePayment:
    """One "payments made" ledger row (or a negative-amount refund/adjustment)."""

    id: int
    job_id: int
    seq: int
    line: int | None
    amount: Decimal
    paid_date: date
    notes: str | None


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
    """Derived *views* over the schedule + payments ledger — not stored columns.

    With the v3 reshape, an invoice's status is computed, never set:
    - SENT     — schedule emitted, ledger empty (or no full-line coverage yet)
    - PAID     — ledger sums to the schedule total (fully satisfied)
    - PARTIAL  — at least one schedule line partially or fully paid, but the
                 whole invoice isn't yet satisfied (was a vestigial member in v2;
                 now genuinely meaningful as a ledger-derived view)
    - OVERDUE  — a schedule line past its due_date whose ledger is short

    Refunds are negative ledger rows; overpayments leave a positive balance —
    neither needs its own status (see docs/design-notes.md#invoices-one-living-document-per-bill).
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
