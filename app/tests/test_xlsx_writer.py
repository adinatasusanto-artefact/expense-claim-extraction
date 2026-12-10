"""The claim writer: a copy of the template with the header, the rate table and one row per receipt."""
from datetime import date

import pytest

import lists
from xlsx_writer import Claim, ClaimHeader


def claim(**fields):
    base = dict(employee_name="Alex Tan", office="ID", receipt_date=date(2026, 9, 30), description="Transport",
                actual_currency="MYR", amount_actual=55.0, category="Taxi")
    return Claim(**{**base, **fields})


def test_claim_refuses_a_category_outside_the_template_list():
    with pytest.raises(ValueError) as error:
        claim(category="Not A Real Category")
    assert str(error.value) == f"'Not A Real Category' is not one of the template's fixed categories: {lists.CATEGORIES}"


def test_claim_refuses_a_chargeable_value_outside_the_template_list():
    with pytest.raises(ValueError) as error:
        claim(chargeable="Maybe")
    assert str(error.value) == f"'Maybe' is not one of the template's fixed Chargeable? values: {lists.CHARGEABLE_OPTIONS}"


@pytest.mark.parametrize("chargeable", [*lists.CHARGEABLE_OPTIONS, None, ""])
def test_claim_accepts_each_chargeable_option_and_no_value(chargeable):
    assert claim(chargeable=chargeable).chargeable == chargeable


@pytest.mark.parametrize("month", [0, 13])
def test_claim_header_refuses_a_month_outside_1_to_12(month):
    with pytest.raises(ValueError) as error:
        ClaimHeader("Alex Tan", "ID", 2026, month)
    assert str(error.value) == f"claim month must be 1-12, got {month}"


def test_claim_header_normalizes_currencies_and_defaults_payout_to_the_office_currency():
    assert ClaimHeader("Alex Tan", "ID", 2026, 9).payout_currency == "IDR"
    assert ClaimHeader("Alex Tan", "ID", 2026, 9, target_currency=" sgd ").target_currency == "SGD"
    assert ClaimHeader("Alex Tan", "ID", 2026, 9, payout_currency="rm").payout_currency == "MYR"
    assert ClaimHeader("Alex Tan", "XX", 2026, 9).payout_currency == "SGD"


def test_header_from_first_claim_takes_employee_office_target_and_month():
    header = ClaimHeader.from_first_claim(claim())
    assert (header.employee_name, header.office, header.claim_year, header.claim_month, header.target_currency,
            header.payout_currency) == ("Alex Tan", "ID", 2026, 9, "SGD", "IDR")
