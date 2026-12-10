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


PHOTO_1 = '[aria-label="Photo and remarks, No. 1, Shop"]'
DESCRIPTION_1 = '[aria-label="Claim description, No. 1"]'


def test_category_change_replaces_only_a_default_description(page, shop, add_receipts):
    add_receipts(shop)
    page.click(PHOTO_1)
    assert page.value(DESCRIPTION_1) == "Meals"
    page.select('[aria-label="Category, No. 1"]', "Taxi")
    assert page.value(DESCRIPTION_1) == "Transport"
    page.fill(DESCRIPTION_1, "Team dinner")
    page.select('[aria-label="Category, No. 1"]', "Meal")
    assert page.value(DESCRIPTION_1) == "Team dinner"


def test_an_empty_description_takes_the_default_of_the_new_category(page, shop, add_receipts):
    add_receipts(shop)
    page.click(PHOTO_1)
    page.fill(DESCRIPTION_1, "")
    page.select('[aria-label="Category, No. 1"]', "Hotel")
    assert page.value(DESCRIPTION_1) == "Hotel"


def test_amount_and_currency_settle_when_the_field_loses_focus(page, shop, add_receipts):
    add_receipts(shop, {**shop, "currency": "IDR", "amount": 50000})
    page.fill('[aria-label="Amount, No. 1"]', "1.250,00")
    page.press('[aria-label="Amount, No. 1"]', "Tab")
    assert page.value('[aria-label="Amount, No. 1"]') == "1,250.00"
    page.fill('[aria-label="Currency, No. 1"]', "")
    page.type('[aria-label="Currency, No. 1"]', "rm")
    assert page.value('[aria-label="Currency, No. 1"]') == "RM"
    page.press('[aria-label="Currency, No. 1"]', "Tab")
    assert page.value('[aria-label="Currency, No. 1"]') == "MYR"
    page.expect_text(sgd(1), "393.52")
    page.fill('[aria-label="Amount, No. 2"]', "44000")
    page.press('[aria-label="Amount, No. 2"]', "Tab")
    assert page.value('[aria-label="Amount, No. 2"]') == "44,000"
    page.fill('[aria-label="Amount, No. 2"]', "abc")
    page.press('[aria-label="Amount, No. 2"]', "Tab")
    assert page.value('[aria-label="Amount, No. 2"]') == "abc"


def test_the_photo_button_opens_and_closes_its_detail_row(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0})
    assert page.attr(PHOTO_1, "aria-expanded") == "false"
    page.click(PHOTO_1)
    assert page.attr(PHOTO_1, "aria-expanded") == "true"
    detail = 'tr.detail[data-no="1"]'
    assert page.attr(f"{detail} td", "colspan") == "9"
    assert page.count(f'{detail} img[alt="Receipt photo: Shop"]') == 1
    assert page.text(f"{detail} a") == "Open full size"
    assert page.attr(f"{detail} a", "target") == "_blank"
    assert page.attr(f"{detail} a", "href") == page.attr(f"{detail} img", "src")
    assert page.attr('[aria-label="Remarks, No. 1"]', "rows") == "3"
    assert page.value('[aria-label="Remarks, No. 1"]') == "Lunch at Shop"
    assert "File: receipt-1.png" in page.text(detail)
    assert page.eval("[...document.querySelectorAll('#rows > tr')].map(tr => tr.className + tr.dataset.no)") == [
        "receipt1", "detail1", "receipt2"]
    page.click('[aria-label="Photo and remarks, No. 2, Shop"]')
    assert page.count("tr.detail") == 2
    page.click(f"{detail} button:text-is('Close')")
    assert page.count("tr.detail") == 1
    assert page.focused() == "Photo and remarks, No. 1, Shop"
    assert page.attr(PHOTO_1, "aria-expanded") == "false"
    page.click('[aria-label="Photo and remarks, No. 2, Shop"]')
    assert page.count("tr.detail") == 0


def test_a_pdf_name_the_server_did_not_render_previews_as_a_document(page, shop, add_receipts):
    add_receipts(shop, data=[b"not a pdf"], names=["scan.pdf"])
    assert page.count('tr.receipt[data-no="1"] img') == 0
    page.click(PHOTO_1)
    assert page.count('tr.detail object[type="application/pdf"][aria-label="Receipt Shop"]') == 1
    assert page.count("tr.detail img") == 0


def three(shop: dict) -> tuple[dict, dict, dict]:
    """Three clean receipts that differ in amount, so none looks like a duplicate."""
    return shop, {**shop, "amount": 20.0}, {**shop, "amount": 30.0}


def test_accept_unflagged_checks_every_converted_row_and_enables_download(page, shop, add_receipts):
    add_receipts(*three(shop))
    page.expect_text("#acceptAllBtn", "Accept 3 unflagged")
    assert not page.enabled("#downloadBtn")
    assert page.text("#downloadLabel") == "3 to check"
    page.click("#acceptAllBtn")
    page.expect("#acceptAllBtn", "hidden")
    assert all(page.checked(f'[aria-label="Checked, No. {n}, Shop"]') for n in (1, 2, 3))
    assert page.enabled("#downloadBtn")
    assert page.text("#downloadLabel") == "Download · 3 receipts"
    assert page.text("#status") == "Accepted 3 receipts. Every receipt is checked; download when ready."
    assert page.focused() == "downloadBtn"


def test_group_headers_stay_hidden_while_every_row_is_unflagged(page, shop, add_receipts):
    add_receipts(*three(shop))
    page.expect_text("#acceptAllBtn", "Accept 3 unflagged")
    assert page.count("tr.group-head") == 0
    assert page.eval("[...document.querySelectorAll('tr.receipt')].map(tr => tr.dataset.group)") == ["ok"] * 3


def test_a_checkbox_waits_for_its_conversion(page, shop, add_receipts):
    box = '[aria-label="Checked, No. 1, Shop"]'
    page.hold(RATES)
    add_receipts(shop)
    page.expect(box, "disabled")
    assert not page.visible("#acceptAllBtn")
    page.release(RATES)
    page.expect(box, "enabled")
    page.click(box)
    assert page.text("#downloadLabel") == "Download · 1 receipt"
    assert page.enabled("#downloadBtn")
    page.fill('[aria-label="Amount, No. 1"]', "13")
    assert page.checked(box)
    page.click(box)
    assert page.text("#downloadLabel") == "1 to check"


def test_accept_unflagged_moves_focus_to_the_heading_while_a_row_stays_unchecked(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": None})
    page.expect_text("#acceptAllBtn", "Accept 1 unflagged")
    page.click("#acceptAllBtn")
    assert page.focused() == "Receipts"
    assert page.text("#downloadLabel") == "1 to check"
    assert page.text("#status") == "Accepted 1 receipt. 1 still needs a look at the top of the table."


def test_reading_status_invites_accepting_the_ready_rows(page, shop, add_receipts):
    add_receipts(*three(shop), at_once=True)
    page.expect_text("#status", "All 3 receipts read. Check them against their photos, then accept 3 unflagged.")


def test_removing_a_row_renumbers_and_undo_restores_it(page, shop, add_receipts):
    add_receipts(*three(shop))
    page.click('[aria-label="Remove No. 2, Shop"]')
    assert page.count("tr.receipt") == 2
    assert page.text('tr.receipt[data-no="2"] td.no') == "02"
    assert page.value('[aria-label="Amount, No. 2"]') == "30.00"
    assert page.text("#status").startswith("Removed No. 2, Shop. Later receipts moved up.")
    assert page.text("#status button") == "Undo"
    assert page.focused() == "Remove No. 2, Shop"
    page.click("#status button")
    assert page.count("tr.receipt") == 3
    assert page.value('[aria-label="Amount, No. 2"]') == "20.00"
    assert page.value('[aria-label="Amount, No. 3"]') == "30.00"
    assert page.text("#status") == "Restored No. 2, Shop."
    assert page.focused() == "Remove No. 2, Shop"


def test_removing_the_last_rows_moves_focus_back_then_to_the_file_input(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0})
    page.click('[aria-label="Remove No. 2, Shop"]')
    assert page.text("#status") == "Removed No. 2, Shop. Undo"
    assert page.focused() == "Remove No. 1, Shop"
    page.click('[aria-label="Remove No. 1, Shop"]')
    assert page.focused() == "files"
    assert page.visible("#emptyState") and not page.visible("#sheet")
    assert page.text("#downloadLabel") == "Download claim"


def test_only_the_last_removal_can_be_undone(page, shop, add_receipts):
    add_receipts(*three(shop))
    page.click('[aria-label="Remove No. 1, Shop"]')
    page.click('[aria-label="Remove No. 1, Shop"]')
    page.click("#status button")
    assert page.count("tr.receipt") == 2
    assert [page.value(f'[aria-label="Amount, No. {n}"]') for n in (1, 2)] == ["20.00", "30.00"]
    assert page.count("#status button") == 0


def test_a_receipt_without_vendor_is_named_by_its_description(page, shop, add_receipts):
    add_receipts({**shop, "vendor": None})
    assert page.count('[aria-label="Remove No. 1, Meals"]') == 1
    assert page.count('[aria-label="Photo and remarks, No. 1, Meals"]') == 1


def test_undo_never_takes_the_claim_past_54_receipts(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0})
    page.click('[aria-label="Remove No. 2, Shop"]')
    page.hold(r"/api/extract$")
    page.set_files("#files", [(f"r{n}.png", "image/png", f"synthetic {n}".encode()) for n in range(53)])
    page.wait("document.querySelectorAll('#queue li').length === 53")
    page.eval("undoRemove()")
    assert page.count("tr.receipt") == 1
    assert page.text("#status") == "The claim template holds 54 receipts; 1 file left out."


def test_a_wide_table_scrolls_inside_the_work_area_and_never_runs_under_the_slip(page, shop, add_receipts):
    add_receipts({**shop, "country_of_booking": None})
    page.eval("document.querySelector('.layout').style.width = '900px'")
    main_overflow = "(() => { const main = document.querySelector('main'); return main.scrollWidth - main.clientWidth; })()"
    assert page.eval(main_overflow) <= 0
