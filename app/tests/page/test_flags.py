"""Part C of ticket RCP-3: rows that need a look are flagged and sit in their own group."""

GROUPS = "[...document.querySelectorAll('tr.receipt')].map(tr => tr.dataset.no + tr.dataset.group)"


def row(no: int) -> str:
    return f'tr.receipt[data-no="{no}"]'


def test_missing_fields_flag_the_row_until_fixed_and_accepted(page, add_receipts):
    add_receipts({"vendor": "Cafe", "date": None, "amount": None, "currency": None, "category": "Coffee",
                  "country_of_booking": None, "remarks": "Coffee at Cafe"})
    page.expect_text('tr.group-head[data-group="look"] .group-title', "Needs a look · 1")
    assert page.attr(row(1), "data-group") == "look"
    assert page.text(f"{row(1)} .flags") == "Date missing · Currency missing · Amount missing · Country not set"
    assert page.attr(f"{row(1)} .flags", "data-kind") == "block"
    for field in ("Date", "Currency", "Amount"):
        assert page.attr(f'[aria-label="{field}, No. 1"]', "aria-invalid") == "true"
    assert page.attr('[aria-label="Category, No. 1"]', "aria-invalid") is None
    page.expect('[aria-label="Accept, No. 1"]', "disabled")
    assert page.count(f"{row(1)} input[type=checkbox]:visible") == 0
    page.fill('[aria-label="Date, No. 1"]', "2026-10-05")
    page.fill('[aria-label="Currency, No. 1"]', "MYR")
    page.fill('[aria-label="Amount, No. 1"]', "12.50")
    page.select('[aria-label="Country of booking, No. 1"]', "Malaysia")
    page.expect_text(f"{row(1)} .flags", "")
    for field in ("Date", "Currency", "Amount"):
        assert page.attr(f'[aria-label="{field}, No. 1"]', "aria-invalid") is None
    assert page.attr(row(1), "data-group") == "look"
    page.expect('[aria-label="Accept, No. 1"]', "enabled")
    page.click('[aria-label="Accept, No. 1"]')
    assert page.attr(row(1), "data-group") == "ok"
    assert page.checked('[aria-label="Checked, No. 1, Cafe"]')
    assert page.text("#status") == "No. 1 accepted."
    assert page.text("#downloadLabel") == "Download · 1 receipt"


def test_an_inr_receipt_blocks_download_until_removed(page, shop, add_receipts):
    add_receipts(shop, {**shop, "vendor": "Bazaar", "currency": "INR", "amount": 500.0, "country_of_booking": "India"})
    page.expect_text(f"{row(2)} td.sgd", "no rate")
    page.expect_text(f"{row(2)} .flags", "No Bank Indonesia rate for INR")
    assert page.attr('[aria-label="Currency, No. 2"]', "aria-invalid") == "true"
    page.expect('[aria-label="Accept, No. 2"]', "disabled")
    page.click("#acceptAllBtn")
    page.expect("#downloadBtn", "disabled")
    assert page.text("#downloadLabel") == "1 to check"
    page.click('[aria-label="Remove No. 2, Bazaar"]')
    page.expect("#downloadBtn", "enabled")


def test_a_row_without_country_is_flagged_but_acceptable(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0, "country_of_booking": None})
    page.expect_text(f"{row(2)} .flags", "Country not set")
    assert page.attr(f"{row(2)} .flags", "data-kind") == "look"
    assert page.attr(row(2), "data-group") == "look"
    page.expect_text("#acceptAllBtn", "Accept 1 unflagged")
    page.expect('[aria-label="Accept, No. 2"]', "enabled")
    page.click('[aria-label="Accept, No. 2"]')
    assert page.attr(row(2), "data-group") == "ok"
    assert page.checked('[aria-label="Checked, No. 2, Shop"]')
    assert page.text(f"{row(2)} .flags") == "Country not set"
    page.expect_text("#acceptAllBtn", "Accept 1 unflagged")
    page.click("#acceptAllBtn")
    assert page.text("#downloadLabel") == "Download · 2 receipts"


def test_unflagged_group_hint_counts_checked_rows_when_both_groups_show(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0}, {**shop, "amount": 30.0},
                 {**shop, "amount": 40.0, "country_of_booking": None})
    page.expect_text("#acceptAllBtn", "Accept 3 unflagged")
    assert page.text('tr.group-head[data-group="ok"] .group-hint') == "0 of 3 checked"
    page.click("#acceptAllBtn")
    assert page.text('tr.group-head[data-group="ok"] .group-title') == "No issues found · 3"
    assert page.text('tr.group-head[data-group="ok"] .group-hint') == "3 of 3 checked"
    assert page.text('tr.group-head[data-group="look"] .group-title') == "Needs a look · 1"
    assert page.text('tr.group-head[data-group="look"] .group-hint') == (
        "Fix what is red, compare possible duplicates, then accept.")
    assert page.eval(GROUPS) == ["4look", "1ok", "2ok", "3ok"]
    assert page.eval("[...document.querySelectorAll('#rows > tr')].map(tr => tr.className)") == [
        "group-head", "receipt", "group-head", "receipt", "receipt", "receipt"]


def test_flags_follow_the_rule_order_and_mark_their_fields(page, shop, add_receipts):
    add_receipts(shop)
    page.click('[aria-label="Photo and remarks, No. 1, Shop"]')
    page.fill('[aria-label="Date, No. 1"]', "")
    page.select('[aria-label="Category, No. 1"]', "Pick a category")
    page.fill('[aria-label="Currency, No. 1"]', "12")
    page.fill('[aria-label="Amount, No. 1"]', "0")
    page.fill('[aria-label="Claim description, No. 1"]', "  ")
    assert page.text(f"{row(1)} .flags") == (
        "Date missing · Pick a category · Currency missing · Amount missing · Description missing: open the photo")
    assert page.attr(f"{row(1)} .flags", "data-kind") == "block"
    for label in ("Date, No. 1", "Category, No. 1", "Currency, No. 1", "Amount, No. 1", "Claim description, No. 1"):
        assert page.attr(f'[aria-label="{label}"]', "aria-invalid") == "true"
    page.fill('[aria-label="Amount, No. 1"]', "-5")
    assert "Amount missing" in page.text(f"{row(1)} .flags")


def test_accept_moves_focus_to_the_next_row_needing_a_look(page, shop, add_receipts):
    add_receipts({**shop, "country_of_booking": None}, {**shop, "amount": 20.0, "country_of_booking": None})
    page.expect('[aria-label="Accept, No. 1"]', "enabled")
    page.click('[aria-label="Accept, No. 1"]')
    assert page.focused() == "Accept, No. 2"
    page.click('[aria-label="Accept, No. 2"]')
    assert page.focused() == "Receipts"
    assert page.text("#status") == "No. 2 accepted."


def test_accept_moves_focus_to_the_first_invalid_field_of_a_blocked_row(page, shop, add_receipts):
    add_receipts({**shop, "amount": None}, {**shop, "amount": 20.0, "country_of_booking": None}, shop)
    page.expect('[aria-label="Accept, No. 2"]', "enabled")
    page.click('[aria-label="Accept, No. 2"]')
    assert page.focused() == "Amount, No. 1"
    page.fill('[aria-label="Amount, No. 1"]', "15")
    page.expect('[aria-label="Accept, No. 1"]', "enabled")
    page.click('[aria-label="Accept, No. 1"]')
    assert page.focused() == "acceptAllBtn"


def test_a_checked_row_moves_up_when_it_gains_a_blocking_flag_after_focus_leaves(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0})
    page.click("#acceptAllBtn")
    page.eval("document.querySelector('[aria-label=\"Category, No. 1\"]').focus()")
    page.select('[aria-label="Category, No. 1"]', "Pick a category")
    assert page.text(f"{row(1)} .flags") == "Pick a category"
    assert page.attr(row(1), "data-group") == "ok"
    assert not page.checked('[aria-label="Checked, No. 1, Shop"]')
    assert not page.enabled('[aria-label="Checked, No. 1, Shop"]')
    page.click("#employee_name")
    assert page.attr(row(1), "data-group") == "look"
    assert page.text("#downloadLabel") == "1 to check"
    page.select('[aria-label="Category, No. 1"]', "Meal")
    assert page.attr(row(1), "data-group") == "look"


def test_a_touched_unflagged_row_stays_down_when_it_loses_its_country(page, shop, add_receipts):
    add_receipts(shop)
    page.select('[aria-label="Country of booking, No. 1"]', "Not set")
    page.click("#employee_name")
    assert page.text(f"{row(1)} .flags") == "Country not set"
    assert page.attr(row(1), "data-group") == "ok"


def test_reading_status_counts_rows_needing_a_look(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0, "country_of_booking": None},
                 {**shop, "amount": 30.0, "country_of_booking": None}, at_once=True)
    page.expect_text("#status", "All 3 receipts read. 2 need a look at the top of the table. Check the rest "
                                "against their photos, then accept 1 unflagged.")
