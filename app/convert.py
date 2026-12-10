"""Claim conversion rules: one month and one rate per currency for the whole claim."""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable

import bi_rates

DEFAULT_TARGET_CURRENCY = "SGD"
_MONTH = re.compile(r"\d{4}-\d{2}")


def claim_month(dates: list[str | None]) -> str:
    """The month most receipts fall in, as "YYYY-MM". A tie goes to the later month; no usable date gives ""."""
    months = Counter(
        value[:7] for value in dates if isinstance(value, str) and _MONTH.fullmatch(value[:7])
    )
    if not months:
        return ""
    return max(months, key=lambda month: (months[month], month))


def code(currency: str | None) -> str:
    """The currency as a code: stripped, upper-cased, alias resolved. None gives ""."""
    stripped = (currency or "").strip().upper()
    return bi_rates.ALIASES.get(stripped, stripped)


def convert(
    amount: float,
    source_currency: str,
    year: int,
    month: int,
    target_currency: str = DEFAULT_TARGET_CURRENCY,
    rate_lookup: Callable[[str, int, int], float] = bi_rates.monthly_sell_rate,
) -> float:
    """The amount in the target currency, through IDR at the month's rates. Unrounded."""
    amount_in_idr = amount
    if code(source_currency) != "IDR":
        amount_in_idr = amount * rate_lookup(bi_rates.normalize_currency(source_currency), year, month)
    if code(target_currency) == "IDR":
        return amount_in_idr
    return amount_in_idr / rate_lookup(bi_rates.normalize_currency(target_currency), year, month)


def rate_per_target(currency: str, target: str, year: int, month: int) -> float:
    """Units of `currency` per 1 unit of `target`: the divisor the claim file uses."""
    if code(currency) == code(target):
        return 1.0

    def idr_per_unit(currency_code: str) -> float:
        if currency_code == "IDR":
            return 1.0
        return bi_rates.monthly_sell_rate(currency_code, year, month)

    return idr_per_unit(code(target)) / idr_per_unit(code(currency))
