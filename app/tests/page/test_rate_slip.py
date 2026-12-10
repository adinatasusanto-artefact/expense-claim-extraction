"""Part D of ticket RCP-3: the rate slip prints the claim beside the table."""

RATES = r"/api/rates\?"
FIRST, SECOND = "#lines li:nth-child(1)", "#lines li:nth-child(2)"


def claim(shop: dict) -> tuple[dict, dict]:
    """The claim of ticket criterion 16: MYR 55.00 and IDR 44,000, both dated 2026-10-05."""
    return ({**shop, "amount": 55.0},
            {**shop, "vendor": "Taxi Co", "currency": "IDR", "amount": 44000, "category": "Taxi"})


def test_slip_heading_names_the_month_employee_and_office(page, shop, add_receipts):
    assert page.text("#slipMonth") == "CLAIM"
    assert page.text("#slipWho") == "EMPLOYEE · ID OFFICE"
    page.fill("#employee_name", "Alex Tan")
    page.select("#office", "SG")
    add_receipts(shop)
    page.expect_text("#slipMonth", "CLAIM · OCT 2026")
    assert page.text("#slipWho") == "ALEX TAN · SG OFFICE"


def test_slip_lines_show_sgd_over_the_original_amount(page, shop, add_receipts):
    add_receipts(*claim(shop))
    page.expect_text(f"{FIRST} .line-value", "17.31")
    assert page.text(f"{FIRST} .line-orig") == "MYR 55.00"
    page.expect_text(f"{SECOND} .line-value", "3.09")
    assert page.text(f"{SECOND} .line-orig") == "IDR 44,000"
    assert (page.text(f"{FIRST} .line-no"), page.text(f"{FIRST} .line-sub")) == ("01", "05.10 · Meal")
    assert (page.text(f"{FIRST} .line-desc"), page.text(f"{SECOND} .line-desc")) == ("Shop", "Taxi Co")
    assert page.attr(FIRST, "data-state") == "ok"
    assert page.count(f"{FIRST} img") == 1
    assert not page.visible("#linesEmpty")
    assert page.count("aside button, aside input, aside select") == 0


def test_slip_lines_show_pending_incomplete_and_the_empty_text(page, shop, add_receipts):
    assert page.text("#linesEmpty") == (
        "No receipts yet. Each one prints here with its converted amount once it is read.")
    assert page.count("#lines li") == 0
    page.hold(RATES)
    add_receipts(shop)
    page.expect_text(f"{FIRST} .line-value", "rate…")
    assert page.attr(FIRST, "data-state") == "pending"
    page.release(RATES)
    page.expect_text(f"{FIRST} .line-value", "3.94")
    page.fill('[aria-label="Currency, No. 1"]', "")
    assert (page.text(f"{FIRST} .line-value"), page.text(f"{FIRST} .line-orig")) == ("–", "??? 12.50")
    assert page.attr(FIRST, "data-state") == "incomplete"
    page.fill('[aria-label="Currency, No. 1"]', "MYR")
    page.fill('[aria-label="Amount, No. 1"]', "")
    assert page.text(f"{FIRST} .line-orig") == "MYR –"


def test_slip_lines_name_a_missing_date_and_category_and_follow_claim_order(page, shop, add_receipts):
    add_receipts({**shop, "vendor": None, "country_of_booking": None}, {**shop, "amount": 20.0})
    page.fill('[aria-label="Date, No. 1"]', "")
    page.select('[aria-label="Category, No. 1"]', "Pick a category")
    assert page.text(f"{FIRST} .line-sub") == "no date · no category"
    assert page.text(f"{FIRST} .line-desc") == "Meals"
    assert page.texts("#lines .line-no") == ["01", "02"]
    page.click('[aria-label="Remove No. 1, Meals"]')
    assert page.texts("#lines .line-desc") == ["Shop"]
