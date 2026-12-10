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


def rate_row(page, term: str) -> list[str]:
    """The main text, the small text and the number of buttons of the rates row with this term."""
    return page.eval(f"""(() => {{
        const dt = [...document.querySelectorAll('#rates dt')].find(node => node.textContent === {term!r});
        const dd = dt.nextElementSibling;
        return [dd.querySelector('.rate-main').textContent, dd.querySelector('.rate-small').textContent,
                dd.querySelectorAll('button').length];
    }})()""")


def test_rates_block_lists_sgd_idr_and_myr_for_october(page, shop, add_receipts):
    add_receipts(*claim(shop))
    page.expect_text("#rates dd:nth-of-type(3) .rate-main", "4,488.46 IDR")
    assert page.texts("#rates dt") == ["SGD Oct 2026", "IDR Oct 2026", "MYR Oct 2026"]
    assert page.texts("#rates .rate-main") == ["14,257.56 IDR", "base currency", "4,488.46 IDR"]
    assert page.texts("#rates .rate-small") == ["per 1 SGD · max of 22 days", "10,000 IDR = 0.7014 SGD",
                                                "max of 22 days · 1 MYR = 0.3148 SGD"]
    assert "BI KURS TRANSAKSI · SELL MAX" in page.text("aside")
    assert "Highest daily BI Sell rate in the claim month, for every receipt, cross-rated through IDR." in page.text(
        "aside")
    assert not page.visible("#ratesEmpty")


def test_try_again_requests_a_failed_rate_again_and_the_row_returns_down(page, shop, add_receipts, bank_indonesia):
    bank_indonesia.fail("MYR")
    add_receipts(shop)
    page.expect_text('tr.receipt[data-no="1"] .flags', "No Bank Indonesia rate for MYR")
    assert page.attr('tr.receipt[data-no="1"]', "data-group") == "look"
    page.expect_text("#rates dd:nth-of-type(3) .rate-main",
                     "Could not read Bank Indonesia's MYR rate for 2026-10: stubbed outage")
    bank_indonesia.heal("MYR")
    page.click("#rates button:text-is('Try again')")
    page.expect_text('tr.receipt[data-no="1"] td.sgd', "3.94")
    assert page.attr('tr.receipt[data-no="1"]', "data-group") == "ok"
    assert page.count("#rates button") == 0
    assert page.eval("performance.getEntriesByType('resource').filter(e => e.name.includes('currency=MYR')).length") == 2


def test_a_row_the_user_edited_stays_up_after_its_rate_arrives(page, shop, add_receipts, bank_indonesia):
    bank_indonesia.fail("MYR")
    add_receipts(shop)
    page.expect_text('tr.receipt[data-no="1"] .flags', "No Bank Indonesia rate for MYR")
    page.fill('[aria-label="Amount, No. 1"]', "13")
    bank_indonesia.heal("MYR")
    page.click("#rates button:text-is('Try again')")
    page.expect_text('tr.receipt[data-no="1"] td.sgd', "4.09")
    assert page.attr('tr.receipt[data-no="1"]', "data-group") == "look"


def test_rates_block_keeps_idr_when_paid_back_in_sgd(page, shop, add_receipts):
    add_receipts(*claim(shop))
    page.expect_text("#rates dd:nth-of-type(3) .rate-main", "4,488.46 IDR")
    page.select("#payout_currency", "SGD")
    assert page.texts("#rates dt") == ["SGD Oct 2026", "IDR Oct 2026", "MYR Oct 2026"]


def test_the_payout_currency_gets_its_own_rates_row(page, shop, add_receipts):
    add_receipts({**shop, "currency": "SGD", "amount": 20, "country_of_booking": "Singapore"})
    assert page.texts("#rates dt") == ["SGD Oct 2026", "IDR Oct 2026"]
    page.select("#payout_currency", "MYR")
    assert page.texts("#rates dt") == ["SGD Oct 2026", "MYR Oct 2026"]


def test_an_sgd_claim_paid_in_sgd_needs_no_rates(page, shop, add_receipts):
    assert page.text("#ratesEmpty") == "Rates appear here once a receipt needs converting."
    page.select("#office", "SG")
    add_receipts({**shop, "currency": "SGD", "amount": 20, "country_of_booking": "Singapore"})
    page.expect_text('tr.receipt[data-no="1"] td.sgd', "20.00")
    assert page.text("#ratesEmpty") == "Rates appear here once a receipt needs converting."
    assert page.count("#rates dt") == 0


def test_a_loading_rate_row_says_it_is_reading_bank_indonesia(page, shop, add_receipts):
    page.hold(RATES)
    add_receipts(shop)
    page.expect_text("#rates dd:nth-of-type(1) .rate-main", "reading Bank Indonesia…")
    assert rate_row(page, "MYR Oct 2026") == ["reading Bank Indonesia…", "first lookup of a month: about 10 s", 0]
    assert rate_row(page, "IDR Oct 2026") == ["base currency", " ", 0]
    page.release(RATES)
    page.expect_text("#rates dd:nth-of-type(2) .rate-small", "10,000 IDR = 0.7014 SGD")


def test_totals_reimbursed_line_and_note_for_a_checked_claim(page, shop, add_receipts):
    add_receipts(*claim(shop))
    page.click("#acceptAllBtn")
    page.expect_text("#total", "20.40")
    assert page.text("#totalCur") == "TOTAL SGD"
    assert (page.text("#payLabel"), page.text("#payValue")) == ("REIMBURSED IN IDR", "290,865")
    assert page.text("#totalNote") == "2 receipts · all checked · ready to download"
    assert "bad" not in (page.attr("#totalNote", "class") or "")


def test_reimbursed_line_hides_when_paid_back_in_sgd(page, shop, add_receipts):
    assert not page.visible("#payTotal")
    add_receipts(*claim(shop))
    page.expect("#payTotal", "visible")
    page.select("#payout_currency", "SGD")
    page.expect("#payTotal", "hidden")
    page.select("#payout_currency", "MYR")
    page.expect_text("#payValue", "64.80")
    assert page.text("#payLabel") == "REIMBURSED IN MYR"
    for no in (1, 2):
        page.fill(f'[aria-label="Date, No. {no}"]', "")
    page.expect("#payTotal", "hidden")


def test_the_reimbursed_value_waits_for_its_rate_and_names_a_missing_one(page, shop, add_receipts):
    add_receipts(*claim(shop))
    page.expect_text("#payValue", "290,865")
    page.hold(RATES)
    page.select("#payout_currency", "USD")
    page.expect_text("#payValue", "rate…")
    page.release(RATES)
    page.expect_text("#payValue", "no rate")


def test_sheet_header_total_equals_the_slip_total(page, shop, add_receipts):
    page.fill("#employee_name", "Alex Tan")
    page.select("#office", "SG")
    add_receipts(*claim(shop))
    page.expect_text("#sheetTotal", "TOTAL SGD 20.40")
    assert page.text("#sheetTotal") == "TOTAL SGD " + page.text("#total")
    assert page.text("#slipMonth") == "CLAIM · OCT 2026"
    assert page.text("#slipWho") == "ALEX TAN · SG OFFICE"


def test_an_inr_receipt_prints_no_rate_and_is_left_out_of_the_total(page, shop, add_receipts):
    add_receipts(*claim(shop),
                 {**shop, "vendor": "Bazaar", "currency": "INR", "amount": 500.0, "country_of_booking": "India"})
    third = "#lines li:nth-child(3)"
    page.expect_text(f"{third} .line-value", "no rate")
    assert page.attr(third, "data-state") == "error"
    assert page.eval("getComputedStyle(document.querySelector('#lines li:nth-child(3) .line-value')).color") == (
        "rgb(179, 38, 30)")
    assert page.text(f"{third} .line-error") == "No Bank Indonesia rate. Remove it or convert by hand."
    assert not page.visible("#lines li:nth-child(1) .line-error")
    assert rate_row(page, "INR Oct 2026") == [
        "Bank Indonesia Kurs Transaksi does not quote 'INR'; enter its rate manually.", "", 0]
    assert page.text("#totalNote") == "Excludes 1 receipt without a Bank Indonesia rate."
    assert "bad" in page.attr("#totalNote", "class")
    assert page.text("#total") == "20.40"
    assert page.text("#sheetTotal") == "TOTAL SGD 20.40"


def test_total_sums_unrounded_amounts(page, shop, add_receipts):
    add_receipts(*({**shop, "amount": 1.0, "date": f"2026-10-0{day}"} for day in (5, 6, 7)))
    page.expect_text("#lines li:nth-child(3) .line-value", "0.31")
    assert page.texts("#lines .line-value") == ["0.31", "0.31", "0.31"]
    assert page.text("#total") == "0.94"


def test_total_note_names_pending_open_and_incomplete_rows(page, shop, add_receipts):
    assert page.text("#totalNote") == ""
    assert page.text("#total") == "0.00"
    page.hold(RATES)
    add_receipts(shop)
    page.expect_text("#totalNote", "Waiting for 1 conversion.")
    page.release(RATES)
    page.expect_text("#totalNote", "1 receipt · 1 still to check")
    page.fill('[aria-label="Amount, No. 1"]', "")
    assert page.text("#totalNote") == "Excludes 1 receipt missing a date, currency or amount."
    assert "bad" in page.attr("#totalNote", "class")


BOXES = """(() => {
    const main = document.querySelector('main').getBoundingClientRect();
    const slip = document.querySelector('aside').getBoundingClientRect();
    return {mainRight: main.right, mainBottom: main.bottom, mainWidth: main.width, slipLeft: slip.left,
            slipTop: slip.top, mainTop: main.top};
})()"""


def test_the_slip_sits_beside_the_work_area(page):
    boxes = page.eval(BOXES)
    assert boxes["slipLeft"] >= boxes["mainRight"]
    assert boxes["slipTop"] == boxes["mainTop"]


def test_the_slip_moves_under_the_work_area_when_both_do_not_fit(page):
    page.eval("document.querySelector('.layout').style.width = '390px'")
    boxes = page.eval(BOXES)
    assert boxes["slipTop"] >= boxes["mainBottom"]
    assert boxes["mainWidth"] >= 300
