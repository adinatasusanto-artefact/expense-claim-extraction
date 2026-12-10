"""Claim conversion rules: one month and one rate per currency for the whole claim."""
from __future__ import annotations

import re
from collections import Counter

_MONTH = re.compile(r"\d{4}-\d{2}")


def claim_month(dates: list[str | None]) -> str:
    """The month most receipts fall in, as "YYYY-MM". A tie goes to the later month; no usable date gives ""."""
    months = Counter(
        value[:7] for value in dates if isinstance(value, str) and _MONTH.fullmatch(value[:7])
    )
    if not months:
        return ""
    return max(months, key=lambda month: (months[month], month))
