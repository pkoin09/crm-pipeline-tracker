"""Human-readable date parsing for CLI inputs (docs/design-notes.md#human-date-input).

``9/1/24`` must read as 2024-09-01, not the DuckDB CAST that reads the ``9``
as the year -> 0009-01-24.
"""

from datetime import date

import pytest

from crm_core.utils import clamp_to_month_end, parse_date


@pytest.mark.parametrize(
    "value,expected",
    [
        ("9/1/24", date(2024, 9, 1)),
        ("9-1-24", date(2024, 9, 1)),
        ("9/1/2024", date(2024, 9, 1)),
        ("9-1-2024", date(2024, 9, 1)),
        ("2024-09-01", date(2024, 9, 1)),
        ("12/31/24", date(2024, 12, 31)),
        ("1/1/25", date(2025, 1, 1)),
    ],
)
def test_parse_date_accepts_common_formats(value, expected):
    assert parse_date(value) == expected


def test_parse_date_rejects_garbage_with_clear_message():
    with pytest.raises(ValueError) as exc:
        parse_date("not-a-date")
    assert "9/1/24" in str(exc.value)  # hint includes the canonical example


def test_parse_date_rejects_empty():
    with pytest.raises(ValueError):
        parse_date("")
    with pytest.raises(ValueError):
        parse_date(None)


def test_clamp_to_month_end():
    assert clamp_to_month_end(30, 2024, 2) == date(2024, 2, 29)   # leap year
    assert clamp_to_month_end(31, 2023, 2) == date(2023, 2, 28)   # not leap
    assert clamp_to_month_end(31, 2024, 1) == date(2024, 1, 31)  # normal fit
    assert clamp_to_month_end(15, 2024, 3) == date(2024, 3, 15)   # no clamp
