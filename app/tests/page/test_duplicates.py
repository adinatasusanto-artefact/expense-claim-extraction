"""Part C of ticket RCP-3: a receipt that looks like an earlier one is flagged as a possible duplicate."""
import pytest

PHOTO_2 = '[aria-label="Photo and remarks, No. 2, Shop"]'
BOX = 'tr.detail[data-no="2"] .dup'


def flags(no: int) -> str:
    return f'tr.receipt[data-no="{no}"] .flags'


def group(page, no: int) -> str:
    return page.attr(f'tr.receipt[data-no="{no}"]', "data-group")


def test_the_same_file_twice_flags_the_second_row(page, shop, add_receipts):
    add_receipts(shop, shop, data=[b"same photo", b"same photo"])
    page.expect_text(flags(2), "Same photo as No. 1")
    assert page.text(flags(1)) == ""
    assert group(page, 1) == "ok" and group(page, 2) == "look"
    assert page.text('[aria-label="Keep both, No. 2"]') == "Keep both"
    page.click(PHOTO_2)
    assert page.text(f"{BOX} .dup-title") == "Same photo as No. 1"
    assert "This exact file is already on the claim. Remove it unless you meant to claim it twice." in page.text(BOX)


def test_same_date_currency_and_amount_flag_the_later_row(page, shop, add_receipts):
    add_receipts(shop, shop)
    page.expect_text(flags(2), "Same date and amount as No. 1")
    assert page.text(flags(1)) == ""


def test_keep_both_clears_the_duplicate_flag(page, shop, add_receipts):
    add_receipts(shop, shop)
    page.click(PHOTO_2)
    assert page.text(f"{BOX} .dup-title") == "Looks like No. 1"
    assert ("Same date, currency and amount as a receipt already on the claim. Compare the photos and decide."
            in page.text(BOX))
    assert "No. 1 · Shop · 2026-10-05 · MYR 12.50" in page.text(BOX)
    assert page.count(f"{BOX} img") == 1
    page.click(f"{BOX} button:text-is('Not a duplicate, keep both')")
    page.expect_text(flags(2), "")
    assert page.text("#status") == "Kept No. 2 as a separate receipt."
    assert page.focused() == "Claim description, No. 2"
    assert not page.visible(BOX)
    assert group(page, 2) == "look"
    assert page.text('[aria-label="Accept, No. 2"]') == "Accept"


def test_duplicate_remove_this_one_keeps_the_first_receipt(page, shop, add_receipts):
    add_receipts(shop, shop)
    page.click(PHOTO_2)
    page.click("tr.detail .dup button:text-is('Duplicate, remove this one')")
    assert page.count("tr.receipt") == 1
    assert page.value('[aria-label="Amount, No. 1"]') == "12.50"
    assert page.text("#status").startswith("Removed No. 2, Shop.")


@pytest.mark.parametrize("change, flagged", [
    ({"amount": 12.504}, True), ({"amount": 12.51}, False), ({"currency": "RM"}, True), ({"currency": "SGD"}, False),
    ({"date": "2026-10-06"}, False),
])
def test_near_match_needs_the_same_date_and_currency_and_an_amount_within_half_a_cent(page, shop, add_receipts,
                                                                                    change, flagged):
    add_receipts(shop, {**shop, **change})
    page.expect('[aria-label="Remove No. 2, Shop"]', "visible")
    assert page.text(flags(2)) == ("Same date and amount as No. 1" if flagged else "")


def test_removing_the_earlier_receipt_clears_the_flag(page, shop, add_receipts):
    add_receipts(shop, shop)
    page.expect_text(flags(2), "Same date and amount as No. 1")
    page.click('[aria-label="Remove No. 1, Shop"]')
    assert page.text(flags(1)) == ""
    assert group(page, 1) == "look"


def test_keep_both_on_the_row_checks_it_and_moves_it_down(page, shop, add_receipts):
    add_receipts(shop, shop)
    page.expect('[aria-label="Keep both, No. 2"]', "enabled")
    page.click('[aria-label="Keep both, No. 2"]')
    assert group(page, 2) == "ok"
    assert page.checked('[aria-label="Checked, No. 2, Shop"]')
    assert page.text(flags(2)) == ""
    assert page.text("#status") == "No. 2 accepted."


def test_an_untouched_row_moves_up_when_an_edit_above_makes_it_a_duplicate(page, shop, add_receipts):
    add_receipts(shop, {**shop, "amount": 20.0})
    assert group(page, 2) == "ok"
    page.fill('[aria-label="Amount, No. 1"]', "20")
    page.click("#employee_name")
    assert group(page, 2) == "look"
    assert page.text(flags(2)) == "Same date and amount as No. 1"


def test_a_touched_row_stays_down_and_its_checkbox_confirms_it_separate(page, shop, add_receipts):
    box = '[aria-label="Checked, No. 2, Shop"]'
    add_receipts(shop, {**shop, "amount": 20.0})
    page.expect(box, "enabled")
    page.click(box)
    page.click(box)
    page.fill('[aria-label="Amount, No. 1"]', "20")
    page.click("#employee_name")
    assert group(page, 2) == "ok"
    assert page.text(flags(2)) == "Same date and amount as No. 1"
    assert not page.checked(box)
    page.click(box)
    assert page.text(flags(2)) == ""
    assert page.checked(box)


def test_a_checked_row_shows_unticked_while_it_looks_like_a_duplicate(page, shop, add_receipts):
    box = '[aria-label="Checked, No. 2, Shop"]'
    add_receipts(shop, {**shop, "amount": 20.0})
    page.click("#acceptAllBtn")
    assert page.text("#downloadLabel") == "Download · 2 receipts"
    page.fill('[aria-label="Amount, No. 1"]', "20")
    assert not page.checked(box)
    assert page.text("#downloadLabel") == "1 to check"
    assert group(page, 2) == "ok"
