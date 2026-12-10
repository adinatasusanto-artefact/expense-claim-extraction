import pytest

import bi_rates
import convert


def test_claim_month_is_the_month_with_the_most_receipts():
    assert convert.claim_month(["2026-09-30", "2026-09-12", "2026-10-02"]) == "2026-09"


def test_claim_month_tie_goes_to_the_later_month():
    assert convert.claim_month(["2026-09-30", "2026-10-02"]) == "2026-10"
    assert convert.claim_month(["2026-10-02", "2026-09-30"]) == "2026-10"


def test_claim_month_is_empty_when_no_date_is_usable():
    assert convert.claim_month(["", None, "2026-1"]) == ""
    assert convert.claim_month([]) == ""


def test_claim_month_skips_unusable_dates_and_counts_the_rest():
    assert convert.claim_month([None, "", "Oct 2026", 20261002, "2026-10-02", "2026/09/30"]) == "2026-10"


def test_claim_month_of_48_september_and_6_october_dates_is_september():
    september = [f"2026-09-{1 + i % 30:02d}" for i in range(48)]
    october = [f"2026-10-{1 + i:02d}" for i in range(6)]
    assert convert.claim_month(september + october) == "2026-09"
    assert convert.claim_month(october + september) == "2026-09"


SEPTEMBER = {"SGD": 14143.4, "MYR": 4436.59, "USD": 18087.99}


def september(code, year, month):
    assert (year, month) == (2026, 9)
    return SEPTEMBER[code]


def test_convert_myr_to_sgd_goes_through_idr():
    result = convert.convert(100, "MYR", 2026, 9, rate_lookup=september)
    assert result == pytest.approx(100 / 3.187898814, rel=1e-9)
    assert round(result, 7) == 31.3686242


def test_convert_rm_equals_myr():
    assert convert.convert(100, "RM", 2026, 9, rate_lookup=september) == pytest.approx(31.3686242, rel=1e-8)
    assert (convert.convert(100, "RM", 2026, 9, rate_lookup=september)
            == convert.convert(100, "MYR", 2026, 9, rate_lookup=september))


def test_convert_idr_to_sgd_divides_by_the_sgd_rate():
    result = convert.convert(1_000_000, "IDR", 2026, 9, rate_lookup=september)
    assert result == pytest.approx(1_000_000 / 14143.4, rel=1e-12)
    assert round(result, 7) == 70.7043568


def test_convert_usd_to_idr_multiplies_by_the_usd_rate():
    result = convert.convert(100, "USD", 2026, 9, target_currency="IDR", rate_lookup=september)
    assert result == pytest.approx(1_808_799.0, rel=1e-12)


def test_convert_inr_raises_unsupported_currency():
    with pytest.raises(bi_rates.UnsupportedCurrency):
        convert.convert(100, "INR", 2026, 9, rate_lookup=september)


def test_convert_to_inr_raises_unsupported_currency():
    with pytest.raises(bi_rates.UnsupportedCurrency):
        convert.convert(100, "SGD", 2026, 9, target_currency="INR", rate_lookup=september)


def test_idr_on_both_sides_converts_with_no_lookup():
    calls = []

    def recording(code, year, month):
        calls.append(code)
        return 1.0

    assert convert.convert(250, "idr", 2026, 9, target_currency="Idr", rate_lookup=recording) == 250
    assert calls == []


def test_convert_defaults_to_sgd_at_the_committed_month_rates():
    assert convert.convert(14143.4, "IDR", 2026, 9) == 1.0


def test_code_strips_upper_cases_and_applies_aliases():
    assert convert.code(" rm ") == "MYR"
    assert convert.code("sgd") == "SGD"
    assert convert.code(None) == ""
