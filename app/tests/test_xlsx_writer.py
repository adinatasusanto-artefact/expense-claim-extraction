"""RCP-5 part A: the claim writer fills a copy of the template. Synthetic data only."""
from datetime import date

import pytest

import lists
import xlsx_writer
from xlsx_writer import Claim, ClaimHeader


def make_claim(**changes):
    fields = dict(employee_name="Alex Tan", office="ID", receipt_date=date(2026, 9, 30), description="Transport",
                  actual_currency="MYR", amount_actual=55.0, category="Taxi")
    fields.update(changes)
    return Claim(**fields)


def test_unknown_category_raises():
    with pytest.raises(ValueError, match="'Not A Real Category' is not one of the template's fixed categories"):
        make_claim(category="Not A Real Category")


def test_unknown_chargeable_raises():
    with pytest.raises(ValueError, match="'Maybe' is not one of the template's fixed Chargeable\\? values"):
        make_claim(chargeable="Maybe")


@pytest.mark.parametrize("option", lists.CHARGEABLE_OPTIONS)
def test_each_chargeable_option_is_accepted(option):
    assert make_claim(chargeable=option).chargeable == option


@pytest.mark.parametrize("month", [0, 13])
def test_header_month_outside_1_12_raises(month):
    with pytest.raises(ValueError, match=f"claim month must be 1-12, got {month}"):
        ClaimHeader("Alex Tan", "SG", 2026, month)


def test_id_office_defaults_payout_to_idr():
    header = ClaimHeader("Alex Tan", "ID", 2026, 9, target_currency=" sgd ")
    assert (header.target_currency, header.payout_currency) == ("SGD", "IDR")


def test_header_from_first_claim_takes_month_from_receipt_date():
    header = ClaimHeader.from_first_claim(make_claim(office="MY"))
    assert (header.employee_name, header.office, header.claim_year, header.claim_month) == ("Alex Tan", "MY", 2026, 9)
    assert header.payout_currency == "MYR"
