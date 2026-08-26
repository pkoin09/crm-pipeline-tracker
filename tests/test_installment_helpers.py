"""Pure installment helpers: even-split amounts + monthly due-date spread.

These are the money/date primitives the invoice ledger reshape (schema v3) builds
on. Kept pure (no DB, no config) so a penny-drift regression or a February
month-end slip is caught here in a millisecond, not downstream in a 3-table flow.
"""

from datetime import date
from decimal import Decimal

import pytest

from crm_core.utils import clamp_to_month_end, clean_amount, split_amount, spread_due_dates


# --- clean_amount (negative sign matters for refunds) -----------------------


def test_clean_amount_preserves_negative_sign():
    """A refund's leading minus must survive cleaning (the ledger reads negative amounts)."""
    assert clean_amount("-$200") == "-200"
    assert clean_amount("-1,200") == "-1200"


def test_clean_amount_strips_currency_and_commas():
    assert clean_amount("$1,200") == "1200"
    assert clean_amount("1,200.50") == "1200.50"
    assert clean_amount("") == "0"
    assert clean_amount("0") == "0"


# --- split_amount ------------------------------------------------------------


def test_split_even_division_is_exact():
    assert split_amount("$1,200", 3) == [Decimal("400.00")] * 3


def test_split_uneven_pennies_fold_into_last():
    # $100 / 3 -> 33.33, 33.33, 33.34 (the last bucket absorbs the remainder)
    parts = split_amount("100", 3)
    assert parts[:2] == [Decimal("33.33"), Decimal("33.33")]
    assert parts[-1] == Decimal("33.34")
    assert sum(parts) == Decimal("100.00")


def test_split_totals_exactly_across_sizes():
    for n in (1, 2, 3, 7, 13):
        parts = split_amount("$1,234.56", n)
        assert sum(parts) == Decimal("1234.56")
        assert len(parts) == n


def test_split_single_returns_whole():
    assert split_amount("$1,200", 1) == [Decimal("1200.00")]


def test_split_rejects_nonpositive():
    with pytest.raises(ValueError):
        split_amount("100", 0)
    with pytest.raises(ValueError):
        split_amount("100", -1)


# --- spread_due_dates -------------------------------------------------------


def test_spread_monthly_anchors_on_start_day():
    out = spread_due_dates(date(2024, 1, 30), 3, every="month")
    assert out == [date(2024, 1, 30), date(2024, 2, 29), date(2024, 3, 30)]


def test_spread_monthly_clamps_feb():
    # Anchor on the 31st: Jan 31, Feb 29 (leap clamp), Mar 31
    out = spread_due_dates(date(2024, 1, 31), 3, every="month")
    assert out[1] == date(2024, 2, 29)
    assert out[2] == date(2024, 3, 31)


def test_spread_monthly_rolls_year():
    out = spread_due_dates(date(2024, 11, 15), 3, every="month")
    assert out == [date(2024, 11, 15), date(2024, 12, 15), date(2025, 1, 15)]


def test_spread_week():
    out = spread_due_dates(date(2024, 1, 1), 3, every="week")
    assert out == [date(2024, 1, 1), date(2024, 1, 8), date(2024, 1, 15)]


def test_spread_explicit_anchor_overrides_start_day():
    out = spread_due_dates(date(2024, 1, 5), 2, every="month", day=31)
    assert out == [date(2024, 1, 5), date(2024, 2, 29)]


def test_spread_rejects_bad_cadence():
    with pytest.raises(ValueError):
        spread_due_dates(date(2024, 1, 1), 3, every="quarterly")


# --- clamp_to_month_end (already tested in test_parse_date; sanity re-check)


def test_clamp_is_idempotent_when_day_fits():
    assert clamp_to_month_end(15, 2024, 3) == date(2024, 3, 15)
