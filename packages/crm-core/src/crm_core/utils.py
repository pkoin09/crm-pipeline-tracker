"""Small pure utility helpers shared across the app."""

import re
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

_AMOUNT_RE = re.compile(r"[^\d.]")

# Human-friendly date formats we accept on the CLI, checked in order. The
# ISO form is last so the common short forms (`9/1/24`) are normalised the way a
# person means them, not the way DuckDB's CAST would (which reads `9` as the
# year -> 0009-01-24). See docs/design-notes.md#human-date-input.
_DATE_FORMATS = (
    "%m/%d/%y",  # 9/1/24
    "%m-%d-%y",  # 9-1-24
    "%m/%d/%Y",  # 9/1/2024
    "%m-%d-%Y",  # 9-1-2024
    "%Y-%m-%d",  # 2024-09-01
)


def clean_amount(value: str) -> str:
    """Strip currency symbols/commas, keeping digits, a decimal point, and a leading sign.

    "$1,200"   -> "1200"
    "1,200.5"  -> "1200.5"
    "-$200"    -> "-200"   (a refund / negative amount keeps its sign)
    ""         -> "0"
    """
    s = str(value).strip()
    neg = s.startswith("-")
    cleaned = _AMOUNT_RE.sub("", s) or "0"
    if neg and cleaned != "0":
        return "-" + cleaned
    return cleaned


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
    docs/design-notes.md#installment-due-dates-clamp-to-month-end.
    """
    from calendar import monthrange

    last = monthrange(year, month)[1]
    return date(year, month, min(day, last))


def split_amount(total: str | Decimal, n: int) -> list[Decimal]:
    """Evenly split ``total`` into ``n`` decimal parts, pennies to the last.

    The parts always sum *exactly* to ``total`` — the rounding remainder is
    folded into the last bucket so ``$100 / 3`` -> ``$33.33, $33.33, $33.34``,
    not three rounds of ``$33.33`` (which lose a cent). Money math lives here,
    never inline in a command — a silent penny drift in the schedule is exactly
    the kind of bug that's hard to spot later.
    """
    if n <= 0:
        raise ValueError("installments must be a positive number")
    total_cents = (Decimal(str(total).replace("$", "").replace(",", "")) * 100)
    base = (total_cents // n).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    parts = [base] * n
    parts[-1] = total_cents - base * (n - 1)
    return [p / 100 for p in parts]


def spread_due_dates(
    start: date, n: int, every: str = "month", day: int | None = None
) -> list[date]:
    """Spread ``n`` due dates from ``start`` by ``every`` (``month``/``week``/
    ``days``), monthly dates anchored on ``day`` of month (clamped at month end).

    Monthly anchoring (the default, and what the user's example uses — "every
    30th") lets Feb shorten to the 28th/29th via :func:`clamp_to_month_end`
    instead of slipping a whole month. ``day`` defaults to ``start.day``.
    """
    if n <= 0:
        raise ValueError("installments must be a positive number")
    if every not in ("month", "week", "days"):
        raise ValueError(f"every must be month/week/days, not {every!r}")
    anchor = day or start.day
    out: list[date] = [start]
    for i in range(1, n):
        if every == "month":
            y, m = start.year, ((start.month - 1 + i) % 12) + 1
            y += (start.month - 1 + i) // 12
            out.append(clamp_to_month_end(anchor, y, m))
        elif every == "week":
            out.append(_add_days(start, 7 * i))
        else:  # days
            out.append(_add_days(start, i))
    return out


def _add_days(start: date, days: int) -> date:
    from datetime import timedelta

    return start + timedelta(days=days)


def parse_money(value: str) -> Decimal:
    """Accept currency formatting, but never silently turn malformed input into zero."""
    import re
    text = str(value).strip()
    if not re.fullmatch(r"-?\$?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?", text):
        raise ValueError("Amount must be a number with at most two decimal places")
    amount = Decimal(text.replace("$", "").replace(",", ""))
    if abs(amount) >= Decimal("100000000"):
        raise ValueError("Amount is too large")
    return amount.quantize(Decimal("0.01"))
