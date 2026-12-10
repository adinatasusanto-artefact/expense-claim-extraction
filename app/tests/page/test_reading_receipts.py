"""Part B of ticket RCP-3: files are read through a queue and join the review table."""
from test_extract import sample
from test_pdf import blank_pdf

EXTRACT = r"/api/extract$"
SAMPLES = ["receipt-01-cafe-myr.png", "receipt-02-taxi-idr.png", "receipt-03-software-usd.png"]


def rows(count: int) -> str:
    return f"document.querySelectorAll('tr.receipt').length === {count}"


def queued(count: int) -> str:
    return f"document.querySelectorAll('#queue li').length === {count}"


def png(name: str, text: str = "") -> tuple[str, str, bytes]:
    return name, "image/png", f"synthetic {text or name}".encode()


def test_three_read_receipts_join_as_rows_01_to_03(page, shop, add_receipts):
    add_receipts(shop, shop, shop, data=[sample(name) for name in SAMPLES], at_once=True)
    for no in (1, 2, 3):
        assert page.text(f'tr.receipt[data-no="{no}"] td.no') == f"0{no}"
        assert page.value(f'[aria-label="Date, No. {no}"]') == "2026-10-05"
        assert page.value(f'[aria-label="Country of booking, No. {no}"]') == "Malaysia"
        assert page.value(f'[aria-label="Category, No. {no}"]') == "Meal"
        assert page.value(f'[aria-label="Currency, No. {no}"]') == "MYR"
        assert page.value(f'[aria-label="Amount, No. {no}"]') == "12.50"
    assert page.visible("#sheet") and not page.visible("#emptyState")
    assert page.text("#sheet h2") == "Receipts"
    assert page.text("#status").startswith("All 3 receipts read.")


def test_drop_zone_offers_images_and_pdfs_and_the_empty_state_shows(page):
    assert page.attr("#drop input[type=file]", "accept") == "image/*,.pdf"
    assert page.attr("#drop input[type=file]", "multiple") is not None
    zone = page.text("#drop")
    assert "Add receipts" in zone
    assert ("Drop the month's photos or PDFs here, or choose them all at once. Each one is read in about "
            "8 seconds and joins the table below.") in zone
    assert page.text("#drop button") == "Choose files"
    assert page.text("#emptyState h2") == "Nothing on the claim yet"
    assert page.text("#emptyState p") == (
        "Add every receipt for the claim at once. Each one lands in a table with its date, country, category "
        "and amount. Rows that need you sit at the top; the rest take one click to accept.")
    assert not page.visible("#sheet") and not page.visible("#queue")


def test_two_files_are_read_at_a_time(page, model, shop):
    model.reply(shop)
    page.hold(EXTRACT)
    page.set_files("#files", [png("a.png"), png("b.png"), png("c.png")])
    page.wait(queued(3))
    assert page.texts("#queue li .queue-label") == ["reading…", "reading…", "waiting"]
    assert page.text("#status").startswith(
        "Reading 3 receipts… about 8 seconds each, 2 at a time. Each one joins the table once read.")
    assert page.count("#status progress") == 1
    assert page.text("#downloadLabel") == "Download claim"
    page.release(EXTRACT)
    page.wait(rows(3))
    page.expect("#queue", "hidden")
    page.hold(EXTRACT)
    page.set_files("#files", [png("d.png")])
    page.expect_text("#downloadLabel", "Reading receipts…")
    assert page.text("#status").startswith("Reading 1 receipt… about 8 seconds each")
    assert not page.enabled("#downloadBtn")
    page.release(EXTRACT)
    page.wait(rows(4))


def test_a_failed_read_offers_retry_and_remove(page, model, shop):
    detail = "Gemini answered 400: API key not valid."
    model.fail(detail)
    page.set_files("#files", [png("lunch.png")])
    page.expect_text("#queue li .queue-label", "couldn't read")
    assert page.attr("#queue li", "data-state") == "failed"
    assert page.attr("#queue li", "title") == detail
    assert page.text("#status") == f"1 receipt couldn't be read: {detail}"
    assert "bad" in page.attr("#status", "class")
    assert page.count('[aria-label="Remove lunch.png"]') == 1
    model.reply(shop)
    page.click('[aria-label="Retry lunch.png"]')
    page.wait(rows(1))
    page.expect("#queue", "hidden")
    model.fail(detail)
    page.set_files("#files", [png("dinner.png")])
    page.expect_text("#downloadLabel", "1 unread: retry or remove")
    page.click('[aria-label="Remove dinner.png"]')
    page.expect("#queue", "hidden")
    assert page.count("#queue li") == 0
    assert page.count("tr.receipt") == 1


def test_a_server_error_without_detail_shows_the_fallback_text(page, model):
    model.crash()
    page.set_files("#files", [png("lunch.png")])
    page.expect_text("#queue li .queue-label", "couldn't read")
    assert page.attr("#queue li", "title") == "The server could not read this receipt."
    assert page.text("#status") == "1 receipt couldn't be read: The server could not read this receipt."


def test_a_receipt_read_before_the_lists_load_joins_after_them(browser, app_url, model, shop):
    model.reply(shop)
    page = browser.open(app_url, ready=False, hold=[r"/api/lists$"])
    try:
        page.set_files("#files", [png("lunch.png")])
        page.wait("performance.getEntriesByType('resource').some(e => e.name.endsWith('/api/extract'))")
        assert page.count("tr.receipt") == 0
        page.release(r"/api/lists$")
        page.wait(rows(1))
        assert page.value('[aria-label="Category, No. 1"]') == "Meal"
    finally:
        page.close()


def test_dropped_files_join_the_queue_like_chosen_files(page, model, shop):
    model.reply(shop)
    page.drop_files("#drop", [png("a.png"), png("b.png")])
    page.wait(rows(2))
    assert page.text("#status").startswith("All 2 receipts read.")


def test_a_pdf_receipt_shows_the_stored_page_image(page, shop, add_receipts):
    add_receipts(shop, data=[blank_pdf(1)], names=["ticket.pdf"])
    src = page.attr('tr.receipt[data-no="1"] img', "src")
    assert src.startswith("/api/receipts/") and src.endswith("/image")


def test_an_image_receipt_shows_the_local_file(page, shop, add_receipts):
    add_receipts(shop)
    assert page.attr('tr.receipt[data-no="1"] img', "src").startswith("blob:")


def test_a_reply_without_description_or_amount_leaves_those_fields_open(page, shop, add_receipts):
    add_receipts({**shop, "amount": None, "currency": " rm ", "country_of_booking": None})
    assert page.value('[aria-label="Amount, No. 1"]') == ""
    assert page.value('[aria-label="Currency, No. 1"]') == "MYR"
    assert page.value('[aria-label="Country of booking, No. 1"]') == ""


def test_row_controls_carry_their_column_and_number_labels(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0}, {**shop, "amount": 30.0})
    for label in ("Date, No. 3", "Country of booking, No. 3", "Category, No. 3", "Currency, No. 3", "Amount, No. 3",
                  "Photo and remarks, No. 3, Shop"):
        assert page.count(f'tr.receipt[data-no="3"] [aria-label="{label}"]') == 1
    countries = page.eval("fetch('/api/countries').then(r => r.json())")
    categories = page.eval("fetch('/api/categories').then(r => r.json())")
    assert len(countries) == 15 and len(categories) == 29
    assert page.options('[aria-label="Country of booking, No. 3"]') == ["Not set", *countries]
    assert page.options('[aria-label="Category, No. 3"]') == ["Pick a category", *categories]
    assert page.attr('[aria-label="Amount, No. 3"]', "inputmode") == "decimal"
    assert page.attr('[aria-label="Currency, No. 3"]', "maxlength") == "3"
    assert page.attr('[aria-label="Date, No. 3"]', "type") == "date"
    assert page.texts("#sheet thead th") == ["No.", "Photo", "Date", "Country", "Category", "Currency", "Amount",
                                             "In SGD", "Checked"]


def test_files_beyond_54_are_left_out_with_a_message(page, model, shop):
    model.reply(shop)
    page.hold(EXTRACT)
    page.set_files("#files", [png(f"r{n}.png") for n in range(60)])
    page.expect_text("#status", "The claim template holds 54 receipts; 6 files left out.")
    assert page.count("#queue li") == 54
    assert "bad" in page.attr("#status", "class")
    page.set_files("#files", [png("r60.png")])
    page.expect_text("#status", "The claim template holds 54 receipts; 1 file left out.")
    assert page.count("#queue li") == 54


def test_the_54_limit_counts_rows_and_queued_files(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0})
    page.hold(EXTRACT)
    page.set_files("#files", [png(f"r{n}.png") for n in range(53)])
    page.expect_text("#status", "The claim template holds 54 receipts; 1 file left out.")
    assert page.count("#queue li") == 52


def test_the_drop_zone_is_outlined_while_files_are_dragged_over_it(page):
    fire = "document.getElementById('drop').dispatchEvent(new Event('{}', {{bubbles: true, cancelable: true}}))"
    assert "over" not in page.attr("#drop", "class")
    assert page.eval(fire.format("dragover")) is False
    assert "over" in page.attr("#drop", "class")
    page.eval(fire.format("dragleave"))
    assert "over" not in page.attr("#drop", "class")


def test_the_status_line_is_a_polite_live_region(page):
    assert (page.attr("#status", "role"), page.attr("#status", "aria-live")) == ("status", "polite")
