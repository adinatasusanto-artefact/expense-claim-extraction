"""RCP-4 part A: flag the receipts that need a look, driven in headless Chrome.

The model is stubbed (live_app.model); the rates come from the committed Bank Indonesia cache.
"""
from playwright.sync_api import expect

from live_app import SHOP_REPLY
from test_review_table import add, files, label, rows


def reply(**changes):
    return dict(SHOP_REPLY, **changes)


def order(page):
    return page.locator("#rows tr.receipt .no").all_inner_texts()


def row(page, n):
    """The row numbered n, wherever the groups put it."""
    return rows(page).filter(has=page.locator(".no", has_text=f"{n:02d}"))


def flags(page, n):
    return row(page, n).locator(".flags")


def accept_button(page, n):
    return label(page, f"Accept, No. {n}")


def test_missing_fields_flag_and_block_accept(page, model):
    model["reply"] = reply(date=None, amount=None, currency=None, category="Coffee", country_of_booking=None)
    add(page, files(1), 1)
    expect(page.locator("#needsTitle")).to_have_text("Needs a look · 1")
    expect(flags(page, 1)).to_have_text("Date missing · Currency missing · Amount missing · Country not set")
    expect(flags(page, 1)).to_have_attribute("data-kind", "block")
    for field in ("Date", "Currency", "Amount"):
        expect(label(page, f"{field}, No. 1")).to_have_attribute("aria-invalid", "true")
    expect(label(page, "Category, No. 1")).not_to_have_attribute("aria-invalid", "true")
    expect(accept_button(page, 1)).to_be_disabled()
    expect(accept_button(page, 1)).to_have_text("Accept")

    label(page, "Date, No. 1").fill("2026-10-05")
    label(page, "Currency, No. 1").fill("MYR")
    label(page, "Amount, No. 1").fill("12.50")
    label(page, "Country of booking, No. 1").select_option("Malaysia")
    expect(flags(page, 1)).to_have_text("")
    expect(page.locator("#needsTitle")).to_have_text("Needs a look · 1")
    expect(label(page, "Date, No. 1")).not_to_have_attribute("aria-invalid", "true")
    expect(accept_button(page, 1)).to_be_enabled()
    accept_button(page, 1).click()
    expect(page.locator("#status")).to_have_text("No. 1 accepted.")
    expect(page.locator("#needsHead")).to_be_hidden()
    expect(label(page, "Checked, No. 1, Shop")).to_be_checked()
    expect(accept_button(page, 1)).to_be_hidden()


def test_country_not_set_accepts_with_flag_kept(page, model):
    model["reply"] = reply(country_of_booking=None)
    add(page, files(1, "a"), 1)
    model["reply"] = reply(amount=20)
    add(page, files(1, "b"), 2)
    expect(page.locator("#needsTitle")).to_have_text("Needs a look · 1")
    expect(flags(page, 1)).to_have_text("Country not set")
    expect(flags(page, 1)).to_have_attribute("data-kind", "look")
    expect(page.locator("#acceptAllBtn")).to_have_text("Accept 1 unflagged")
    expect(accept_button(page, 1)).to_be_enabled()
    accept_button(page, 1).click()
    expect(page.locator("#needsHead")).to_be_hidden()
    expect(label(page, "Checked, No. 1, Shop")).to_be_checked()
    expect(flags(page, 1)).to_have_text("Country not set")


def test_row_moves_up_only_after_focus_leaves(page, model):
    add(page, files(1, "a"), 1)
    model["reply"] = reply(amount=20)
    add(page, files(1, "b"), 2)
    amount = label(page, "Amount, No. 2")
    amount.fill("")
    expect(flags(page, 2)).to_have_text("Amount missing")
    assert order(page) == ["01", "02"]
    expect(page.locator("#needsHead")).to_be_hidden()
    page.locator("#sheetHeading").focus()
    expect(page.locator("#needsTitle")).to_have_text("Needs a look · 1")
    assert order(page) == ["02", "01"]


def test_accept_focuses_next_needs_row(page, model):
    model["reply"] = reply(country_of_booking=None)
    add(page, files(1, "a"), 1)
    model["reply"] = reply(country_of_booking=None, amount=20)
    add(page, files(1, "b"), 2)
    model["reply"] = reply(amount=None)
    add(page, files(1, "c"), 3)
    expect(page.locator("#needsTitle")).to_have_text("Needs a look · 3")
    accept_button(page, 1).click()
    expect(accept_button(page, 2)).to_be_focused()
    accept_button(page, 2).click()
    expect(label(page, "Amount, No. 3")).to_be_focused()
    label(page, "Amount, No. 3").fill("30")
    expect(accept_button(page, 3)).to_be_enabled()
    accept_button(page, 3).click()
    expect(page.locator("#status")).to_have_text("No. 3 accepted.")
    expect(page.get_by_role("heading", name="Receipts")).to_be_focused()


def test_description_missing_marks_field_invalid(page, model):
    add(page, files(1), 1)
    rows(page).nth(0).locator("button.photo").click()
    description = page.get_by_label("Claim description", exact=True)
    expect(description).not_to_have_attribute("aria-invalid", "true")
    description.fill("   ")
    expect(flags(page, 1)).to_have_text("Description missing: open the photo")
    expect(flags(page, 1)).to_have_attribute("data-kind", "block")
    expect(description).to_have_attribute("aria-invalid", "true")
    description.fill("Team coffee")
    expect(flags(page, 1)).to_have_text("")
    expect(description).not_to_have_attribute("aria-invalid", "true")


def test_inr_blocks_accept_and_download(page, model):
    add(page, files(1, "a"), 1)
    model["reply"] = reply(currency="INR", amount=500)
    add(page, files(1, "b"), 2)
    expect(row(page, 2).locator(".sgd")).to_have_text("no rate")
    expect(flags(page, 2)).to_have_text("No Bank Indonesia rate for INR")
    expect(flags(page, 2)).to_have_attribute("data-kind", "block")
    expect(label(page, "Currency, No. 2")).to_have_attribute("aria-invalid", "true")
    expect(accept_button(page, 2)).to_be_disabled()
    label(page, "Checked, No. 1, Shop").check()
    expect(page.locator("#downloadBtn")).to_be_disabled()
    label(page, "Remove No. 2, Shop").click()
    expect(page.locator("#downloadBtn")).to_be_enabled()
