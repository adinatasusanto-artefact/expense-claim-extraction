import sys
from datetime import date

import pytest

import bi_rates


def test_parse_chart_data_keys_each_sell_value_by_its_date():
    result = bi_rates.parse_chart_data(
        {"categories": ["Sep 01, 2026", "Sep 02, 2026", "Sep 03, 2026", "Sep 30, 2026"],
         "sell": [14016.61, 13999.39, 14027.85, 14143.4]}
    )
    assert len(result) == 4 and all(isinstance(day, date) for day in result)
    assert result[date(2026, 9, 30)] == 14143.4


def test_parse_chart_data_divides_jpy_by_its_quote_unit_of_100():
    result = bi_rates.parse_chart_data(
        {"categories": ["Oct 01, 2026", "Oct 02, 2026"], "sell": [11351.87, 11587.69]}, "JPY"
    )
    assert list(result) == [date(2026, 10, 1), date(2026, 10, 2)]
    assert list(result.values()) == pytest.approx([113.5187, 115.8769], rel=1e-12)


def test_parse_chart_data_returns_the_days_oldest_first():
    result = bi_rates.parse_chart_data(
        {"categories": ["Sep 03, 2026", "Sep 01, 2026"], "sell": [14027.85, 14016.61]}
    )
    assert list(result.items()) == [(date(2026, 9, 1), 14016.61), (date(2026, 9, 3), 14027.85)]


def test_normalize_currency_maps_rm_to_myr():
    assert bi_rates.normalize_currency("rm") == "MYR"


def test_every_supported_currency_normalizes_to_itself():
    assert bi_rates.SUPPORTED_CURRENCIES == {
        "AED", "AUD", "BND", "CAD", "CHF", "CNH", "CNY", "DKK", "EUR", "GBP",
        "HKD", "JPY", "KRW", "KWD", "LAK", "MYR", "NOK", "NZD", "PGK", "PHP",
        "SAR", "SEK", "SGD", "THB", "USD", "VND",
    }
    for code in sorted(bi_rates.SUPPORTED_CURRENCIES):
        assert bi_rates.normalize_currency(code) == code


def test_normalize_currency_refuses_inr_with_the_manual_rate_text():
    with pytest.raises(bi_rates.UnsupportedCurrency) as raised:
        bi_rates.normalize_currency("INR")
    assert isinstance(raised.value, ValueError)
    assert str(raised.value) == "Bank Indonesia Kurs Transaksi does not quote 'INR'; enter its rate manually."


def test_normalize_currency_names_an_unknown_code_as_the_caller_gave_it():
    with pytest.raises(bi_rates.UnsupportedCurrency) as raised:
        bi_rates.normalize_currency("inr")
    assert str(raised.value) == "Bank Indonesia Kurs Transaksi does not quote 'inr'; enter its rate manually."


def test_tests_never_reach_bank_indonesia():
    with pytest.raises(AssertionError, match="a test tried to reach Bank Indonesia"):
        bi_rates.fetch_daily_sell_rates("SGD", 2026, 9)


@pytest.mark.parametrize("data", [None, {"categories": ["Sep 01, 2026"], "sell": None}])
def test_a_page_without_a_sell_chart_raises_the_page_structure_error(data):
    with pytest.raises(RuntimeError) as raised:
        bi_rates._require_sell_chart(data, "SGD", 2026, 9)
    assert str(raised.value) == ("Bank Indonesia's page returned no chart for SGD 2026-09; "
                                 "its page structure may have changed since this module was written.")


def test_a_page_with_a_sell_chart_is_passed_on_unchanged():
    data = {"categories": ["Sep 01, 2026"], "sell": [14016.61]}
    assert bi_rates._require_sell_chart(data, "SGD", 2026, 9) == data


def test_importing_the_app_loads_no_playwright():
    import main  # noqa: F401
    assert "playwright" not in sys.modules
