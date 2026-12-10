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
