"""Small pure utility helpers shared across the app."""

import re

_AMOUNT_RE = re.compile(r"[^\d.]")


def clean_amount(value: str) -> str:
    """Strip currency symbols/commas, keeping digits and a decimal point.

    "$1,200"  -> "1200"
    "1,200.5" -> "1200.5"
    ""        -> "0"
    """
    return _AMOUNT_RE.sub("", str(value)) or "0"
