"""The page's amount, currency and month rules, checked as vectors in the browser."""
import json

import pytest

import convert


def call(page, function, *args):
    return page.eval(f"{function}({', '.join(json.dumps(arg) for arg in args)})")


@pytest.mark.parametrize("typed, parsed", [
    ("1.234,56", 1234.56), ("1,234.56", 1234.56), ("12,5", 12.5), ("12,50", 12.5), ("44,000", 44000),
    ("1.250,00", 1250), (" 1 250,00 ", 1250), ("12.50", 12.5), ("1,234,567", 1234567), ("", None), ("abc", None),
    ("12abc", None),
])
def test_parse_amount_reads_both_separator_styles(page, typed, parsed):
    assert call(page, "parseAmount", typed) == parsed


@pytest.mark.parametrize("value, code, shown", [
    (12.5, "MYR", "12.50"), (1250, "MYR", "1,250.00"), (44000, "IDR", "44,000"), (1500.4, "JPY", "1,500"),
    (12000, "KRW", "12,000"), (25000, "VND", "25,000"),
])
def test_format_amount_uses_two_decimals_or_whole_units(page, value, code, shown):
    assert call(page, "formatAmount", value, code) == shown


@pytest.mark.parametrize("text, code", [(" rm ", "MYR"), ("sgd", "SGD"), (None, ""), ("Rm", "MYR"), (" usd", "USD")])
def test_currency_code_trims_upper_cases_and_reads_rm_as_myr(page, text, code):
    assert call(page, "currencyCode", text) == code


@pytest.mark.parametrize("dates", [
    ["2026-10-05", "2026-10-06", "2026-09-30"], ["2026-09-30", "2026-10-01"], ["", None], ["2026-10", "bad"], [],
])
def test_claim_month_matches_the_server_rule(page, dates):
    assert call(page, "claimMonth", dates) == convert.claim_month(dates)


def test_month_label_is_the_short_month_and_the_year(page):
    assert call(page, "monthLabel", "2026-10") == "Oct 2026"


@pytest.mark.parametrize("dates, span", [
    (["2026-10-05", "2026-10-09"], "Oct 2026"),
    (["2026-10-05", "2026-09-30"], "Sep and Oct 2026"),
    (["2026-10-05", "2026-08-01", "2026-09-30", None], "Aug, Sep and Oct 2026"),
    (["2026-01-02", "2025-12-30"], "Dec 2025 and Jan 2026"),
    ([None], ""),
])
def test_month_span_names_each_month_once(page, dates, span):
    assert call(page, "monthSpan", dates) == span
