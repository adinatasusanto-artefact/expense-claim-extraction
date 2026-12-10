"""Part B of ticket RCP-3: the review table converts, edits in place, checks and removes receipts."""
from test_extract import sample

RATES = r"/api/rates\?"
SAMPLES = ["receipt-01-cafe-myr.png", "receipt-02-taxi-idr.png", "receipt-03-software-usd.png"]
RATE_REQUESTS = ("performance.getEntriesByType('resource').map(e => e.name)"
                 ".filter(name => name.includes('/api/rates')).map(name => name.split('?')[1]).sort()")


def sgd(no: int) -> str:
    return f'tr.receipt[data-no="{no}"] td.sgd'


def test_read_rows_convert_at_the_october_rates_and_name_the_claim_month(page, shop, add_receipts):
    add_receipts(shop, shop, shop, data=[sample(name) for name in SAMPLES], at_once=True)
    for no in (1, 2, 3):
        page.expect_text(sgd(no), "3.94")
    page.expect_text("#sheetMeta", "3 receipts dated Oct 2026. Claim month Oct 2026, from most of the receipts: "
                                   "the form's Month and the Bank Indonesia rates for every amount.")


def test_typed_amounts_and_currency_reconvert_the_row(page, shop, add_receipts):
    add_receipts(shop)
    page.fill('[aria-label="Amount, No. 1"]', "1.250,00")
    page.expect_text(sgd(1), "393.52")
    page.fill('[aria-label="Amount, No. 1"]', "12,5")
    page.expect_text(sgd(1), "3.94")
    page.fill('[aria-label="Currency, No. 1"]', "IDR")
    page.fill('[aria-label="Amount, No. 1"]', "44,000")
    page.expect_text(sgd(1), "3.09")


def test_clearing_every_date_leaves_every_row_unconverted(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0}, {**shop, "amount": 30.0})
    for no in (1, 2, 3):
        page.fill(f'[aria-label="Date, No. {no}"]', "")
    for no in (1, 2, 3):
        page.expect_text(sgd(no), "–")
    page.expect_text("#sheetMeta", "3 receipts.")


def test_rows_convert_at_the_claim_month_and_the_summary_names_every_month(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0}, {**shop, "amount": 30.0, "date": "2026-09-30"})
    page.expect_text(sgd(3), "9.44")
    page.expect_text("#sheetMeta", "3 receipts dated Sep and Oct 2026. Claim month Oct 2026, from most of the "
                                   "receipts: the form's Month and the Bank Indonesia rates for every amount.")


def test_in_sgd_reads_rate_while_loading_and_no_rate_on_failure(browser, app_url, page, shop, add_receipts,
                                                                 bank_indonesia):
    page.hold(RATES)
    add_receipts(shop)
    page.expect_text(sgd(1), "rate…")
    page.release(RATES)
    page.expect_text(sgd(1), "3.94")
    bank_indonesia.fail("MYR")
    page.fill('[aria-label="Date, No. 1"]', "2026-10-06")
    page.expect_text(sgd(1), "3.94")
    other = browser.open(app_url)
    try:
        other.set_files("#files", [("lunch.png", "image/png", b"synthetic receipt 1")])
        other.expect_text(sgd(1), "no rate")
    finally:
        other.close()


def test_a_currency_that_is_no_code_or_a_missing_amount_shows_a_dash(page, shop, add_receipts):
    add_receipts(shop)
    page.expect_text(sgd(1), "3.94")
    page.fill('[aria-label="Currency, No. 1"]', "M1")
    page.expect_text(sgd(1), "–")
    page.fill('[aria-label="Currency, No. 1"]', "rm")
    page.expect_text(sgd(1), "3.94")
    page.fill('[aria-label="Amount, No. 1"]', "")
    page.expect_text(sgd(1), "–")


def test_an_sgd_row_shows_its_own_amount_without_a_rate_request(page, shop, add_receipts):
    page.select("#office", "SG")
    add_receipts({**shop, "currency": "SGD", "amount": 20, "country_of_booking": "Singapore"})
    page.expect_text(sgd(1), "20.00")
    assert page.eval(RATE_REQUESTS) == []


def test_each_currency_month_is_requested_once(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0}, {**shop, "amount": 30.0},
                 {**shop, "currency": "IDR", "amount": 44000})
    page.expect_text(sgd(4), "3.09")
    for no, typed in ((1, "13"), (2, "21"), (4, "45,000")):
        page.fill(f'[aria-label="Amount, No. {no}"]', typed)
    page.expect_text(sgd(4), "3.16")
    assert page.eval(RATE_REQUESTS) == ["currency=MYR&year=2026&month=10", "currency=SGD&year=2026&month=10"]


def test_typing_an_amount_key_by_key_keeps_focus_in_the_cell(page, shop, add_receipts):
    add_receipts(shop)
    page.fill('[aria-label="Amount, No. 1"]', "")
    page.type('[aria-label="Amount, No. 1"]', "55")
    assert page.value('[aria-label="Amount, No. 1"]') == "55"
    assert page.focused() == "Amount, No. 1"
    page.expect_text(sgd(1), "17.31")
