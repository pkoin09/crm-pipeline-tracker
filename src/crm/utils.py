"""Small pure utility helpers shared across the app."""

import re
from datetime import date, datetime

_AMOUNT_RE = re.compile(r"[^\d.]")

# Human-friendly date formats we accept on the CLI, checked in order. The
# ISO form is last so the common short forms (`9/1/24`) are normalised the way a
# person means them, not the way DuckDB's CAST would (which reads `9` as the
# year -> 0009-01-24). See current-context.md TODO-A.
_DATE_FORMATS = (
    "%m/%d/%y",  # 9/1/24
    "%m-%d-%y",  # 9-1-24
    "%m/%d/%Y",  # 9/1/2024
    "%m-%d-%Y",  # 9-1-2024
    "%Y-%m-%d",  # 2024-09-01
)


def clean_amount(value: str) -> str:
    """Strip currency symbols/commas, keeping digits and a decimal point.

    "$1,200"  -> "1200"
    "1,200.5" -> "1200.5"
    ""        -> "0"
    """
    return _AMOUNT_RE.sub("", str(value)) or "0"


def parse_date(value: str | None) -> date:
    """Parse a human-friendly date string to a :class:`datetime.date`.

    Accepts ``9/1/24``, ``9-1-24``, ``9/1/2024``, ``9-1-2024`` and ISO
    ``2024-09-01``. Raises ``ValueError`` with a helpful message on anything
    else, so callers can surface a clear CLI error instead of letting DuckDB
    quietly coerce ``9/1/24`` into year 0009.
    """
    if not value:
        raise ValueError("a date is required")
    cleaned = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"invalid date {value!r}: use M/D/YY, M-D-YY, or YYYY-MM-DD (e.g. 9/1/24)"
    )


def clamp_to_month_end(day: int, year: int, month: int) -> date:
    """Return a date for ``day`` of ``month``/``year``, clamping to month end
    if ``day`` overshoots the month's length.

    Used for installment due dates that target "the 30th/31st" — months without
    that many days settle on their last day (e.g. Feb 30 -> Feb 28/29). See
    current-context.md (installments decision: clamp to month-end).
    """
    from calendar import monthrange

    last = monthrange(year, month)[1]
    return date(year, month, min(day, last))
