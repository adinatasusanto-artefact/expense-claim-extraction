import json
import sys
from datetime import date

import pytest

import bi_rates

ONE_SEPTEMBER_DAY = {date(2026, 9, 1): 14100.0}


@pytest.fixture
def bi_cache(monkeypatch, tmp_path):
    path = tmp_path / "cache.json"
    monkeypatch.setattr(bi_rates, "CACHE_PATH", path)
    return path


@pytest.fixture
def stub_fetch(monkeypatch):
    def install(result):
        calls = []

        def fetch(currency, year, month, *args, **kwargs):
            calls.append((currency, year, month))
            return dict(result)

        monkeypatch.setattr(bi_rates, "fetch_daily_sell_rates", fetch)
        return calls

    return install


@pytest.fixture
def december_2026(monkeypatch):
    monkeypatch.setattr(bi_rates, "today", lambda: date(2026, 12, 10))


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


@pytest.mark.parametrize("currency, year, month, rate",
                         [("SGD", 2026, 9, 14143.4), ("RM", 2026, 9, 4436.59), ("USD", 2026, 10, 18273.92)])
def test_monthly_sell_rate_reads_the_committed_cache(december_2026, currency, year, month, rate):
    assert bi_rates.monthly_sell_rate(currency, year, month) == rate


def test_committed_cache_gives_22_days_oldest_first(december_2026):
    rates = bi_rates.daily_sell_rates("SGD", 2026, 9)
    assert len(rates) == 22
    assert list(rates) == sorted(rates)
    assert rates[date(2026, 9, 1)] == 14016.61


def test_closed_month_is_fetched_once_and_written_to_disk(bi_cache, stub_fetch, december_2026):
    calls = stub_fetch(ONE_SEPTEMBER_DAY)
    for currency in ("SGD", "sgd", "SGD"):
        assert bi_rates.daily_sell_rates(currency, 2026, 9) == {date(2026, 9, 1): 14100.0}
    assert calls == [("SGD", 2026, 9)]
    assert json.loads(bi_cache.read_text(encoding="utf-8")) == {"SGD:2026-09": {"2026-09-01": 14100.0}}


def test_cache_file_is_written_indented_with_sorted_keys(bi_cache, stub_fetch, december_2026):
    bi_cache.write_text(json.dumps({"USD:2026-09": {"2026-09-01": 17834.73}}), encoding="utf-8")
    stub_fetch({date(2026, 9, 2): 13999.39, date(2026, 9, 1): 14016.61})
    bi_rates.daily_sell_rates("SGD", 2026, 9)
    assert bi_cache.read_text(encoding="utf-8") == (
        '{\n  "SGD:2026-09": {\n    "2026-09-01": 14016.61,\n    "2026-09-02": 13999.39\n  },\n'
        '  "USD:2026-09": {\n    "2026-09-01": 17834.73\n  }\n}'
    )


def test_fetch_receives_the_normalized_code_and_the_headless_flag(bi_cache, monkeypatch, december_2026):
    seen = []

    def fetch(currency, year, month, headless=False):
        seen.append((currency, year, month, headless))
        return {date(2026, 9, 1): 4434.29}

    monkeypatch.setattr(bi_rates, "fetch_daily_sell_rates", fetch)
    bi_rates.daily_sell_rates("rm", 2026, 9, headless=True)
    assert seen == [("MYR", 2026, 9, True)]


def test_running_month_is_fetched_once_per_day_and_never_written_to_disk(bi_cache, stub_fetch, monkeypatch):
    clock = {"today": date(2026, 11, 10)}
    monkeypatch.setattr(bi_rates, "today", lambda: clock["today"])
    calls = stub_fetch({date(2026, 11, 2): 14200.0})
    bi_rates.daily_sell_rates("SGD", 2026, 11)
    bi_rates.daily_sell_rates("SGD", 2026, 11)
    assert len(calls) == 1
    clock["today"] = date(2026, 11, 11)
    assert bi_rates.daily_sell_rates("SGD", 2026, 11) == {date(2026, 11, 2): 14200.0}
    assert len(calls) == 2
    assert not bi_cache.exists()


def test_running_month_is_never_read_from_disk(bi_cache, stub_fetch, monkeypatch):
    monkeypatch.setattr(bi_rates, "today", lambda: date(2026, 11, 10))
    bi_cache.write_text(json.dumps({"SGD:2026-11": {"2026-11-02": 1.0}}), encoding="utf-8")
    calls = stub_fetch({date(2026, 11, 2): 14200.0})
    assert bi_rates.daily_sell_rates("SGD", 2026, 11) == {date(2026, 11, 2): 14200.0}
    assert len(calls) == 1


def test_month_after_the_running_month_is_never_written_to_disk(bi_cache, stub_fetch, monkeypatch):
    monkeypatch.setattr(bi_rates, "today", lambda: date(2026, 11, 10))
    calls = stub_fetch({date(2026, 12, 1): 14300.0})
    assert bi_rates.daily_sell_rates("SGD", 2026, 12) == {date(2026, 12, 1): 14300.0}
    assert len(calls) == 1
    assert not bi_cache.exists()


def test_december_of_last_year_is_a_closed_month_in_january(bi_cache, stub_fetch, monkeypatch):
    monkeypatch.setattr(bi_rates, "today", lambda: date(2027, 1, 4))
    stub_fetch({date(2026, 12, 1): 14300.0})
    bi_rates.daily_sell_rates("SGD", 2026, 12)
    assert json.loads(bi_cache.read_text(encoding="utf-8")) == {"SGD:2026-12": {"2026-12-01": 14300.0}}


def test_closed_month_is_read_from_disk_without_a_fetch(bi_cache, december_2026):
    bi_cache.write_text(json.dumps({"SGD:2026-09": {"2026-09-01": 14100.0}}), encoding="utf-8")
    assert bi_rates.daily_sell_rates("SGD", 2026, 9) == {date(2026, 9, 1): 14100.0}


def test_closed_month_write_keeps_the_other_months_in_the_file(bi_cache, stub_fetch, december_2026):
    bi_cache.write_text(json.dumps({"MYR:2026-09": {"2026-09-01": 4434.29}}), encoding="utf-8")
    stub_fetch(ONE_SEPTEMBER_DAY)
    bi_rates.daily_sell_rates("SGD", 2026, 9)
    assert json.loads(bi_cache.read_text(encoding="utf-8")) == {
        "MYR:2026-09": {"2026-09-01": 4434.29},
        "SGD:2026-09": {"2026-09-01": 14100.0},
    }


@pytest.mark.parametrize("content", ["not json", "[1, 2]", '{"SGD:2026-09": {"first": "x"}}'])
def test_unreadable_cache_file_counts_as_empty(bi_cache, stub_fetch, december_2026, content):
    bi_cache.write_text(content, encoding="utf-8")
    calls = stub_fetch(ONE_SEPTEMBER_DAY)
    assert bi_rates.daily_sell_rates("SGD", 2026, 9) == {date(2026, 9, 1): 14100.0}
    assert len(calls) == 1
    assert json.loads(bi_cache.read_text(encoding="utf-8")) == {"SGD:2026-09": {"2026-09-01": 14100.0}}


def test_failed_cache_write_is_ignored(tmp_path, stub_fetch, monkeypatch, december_2026):
    monkeypatch.setattr(bi_rates, "CACHE_PATH", tmp_path / "missing" / "cache.json")
    stub_fetch(ONE_SEPTEMBER_DAY)
    assert bi_rates.daily_sell_rates("SGD", 2026, 9) == {date(2026, 9, 1): 14100.0}


def test_empty_fetch_raises_and_caches_nothing(bi_cache, stub_fetch, december_2026):
    calls = stub_fetch({})
    for _ in range(2):
        with pytest.raises(RuntimeError) as raised:
            bi_rates.daily_sell_rates("SGD", 2026, 9)
        assert str(raised.value) == "Bank Indonesia published no SGD rate for 2026-09."
    assert len(calls) == 2
    assert not bi_cache.exists()


def test_a_caller_cannot_change_the_cached_series(bi_cache, stub_fetch, december_2026):
    stub_fetch(ONE_SEPTEMBER_DAY)
    bi_rates.daily_sell_rates("SGD", 2026, 9).clear()
    assert bi_rates.daily_sell_rates("SGD", 2026, 9) == {date(2026, 9, 1): 14100.0}


def test_daily_sell_rates_refuses_inr_before_any_fetch(bi_cache, stub_fetch, december_2026):
    calls = stub_fetch(ONE_SEPTEMBER_DAY)
    with pytest.raises(bi_rates.UnsupportedCurrency):
        bi_rates.daily_sell_rates("INR", 2026, 9)
    assert calls == []


def test_apply_rule_takes_the_highest_rate_under_max():
    assert bi_rates.apply_rule({date(2026, 9, 1): 1.0, date(2026, 9, 2): 3.0}) == 3.0


def test_apply_rule_takes_the_mean_under_avg(monkeypatch):
    monkeypatch.setattr(bi_rates, "RATE_RULE", "avg")
    assert bi_rates.apply_rule({date(2026, 9, 1): 1.0, date(2026, 9, 2): 3.0}) == 2.0


def test_apply_rule_refuses_an_unknown_rule(monkeypatch):
    monkeypatch.setattr(bi_rates, "RATE_RULE", "median")
    with pytest.raises(ValueError):
        bi_rates.apply_rule({date(2026, 9, 1): 1.0})


def test_a_fetched_series_is_returned_oldest_first(bi_cache, stub_fetch, december_2026):
    stub_fetch({date(2026, 9, 2): 13999.39, date(2026, 9, 1): 14016.61})
    assert list(bi_rates.daily_sell_rates("SGD", 2026, 9)) == [date(2026, 9, 1), date(2026, 9, 2)]
