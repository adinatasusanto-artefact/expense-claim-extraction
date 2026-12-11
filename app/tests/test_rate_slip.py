"""RCP-4 part B: the rate slip beside the table, driven in headless Chrome.

The model is stubbed (live_app.model); the rates come from the committed Bank Indonesia cache.
"""
from playwright.sync_api import expect

from live_app import SHOP_REPLY
from test_review_table import add, files, hold


def reply(**changes):
    return dict(SHOP_REPLY, **changes)


def two_receipt_claim(page, model):
    """MYR 55.00 and IDR 44,000, both dated 2026-10-05, both checked. Office ID, so IDR is reimbursed."""
    model["reply"] = reply(amount=55, currency="MYR")
    add(page, files(1, "a"), 1)
    model["reply"] = reply(amount=44000, currency="IDR")
    add(page, files(1, "b"), 2)
    page.click("#acceptAllBtn")
    expect(page.locator("#downloadBtn")).to_be_enabled()


def line(page, n):
    return page.locator("#lines li").nth(n - 1)


def test_slip_lines_show_converted_amounts(page, model):
    two_receipt_claim(page, model)
    expect(page.locator("#lines li")).to_have_count(2)
    first, second = line(page, 1), line(page, 2)
    expect(first.locator(".no")).to_have_text("01")
    expect(first.locator(".desc")).to_have_text("Shop")
    expect(first.locator(".sub")).to_have_text("05.10 · Meal")
    expect(first.locator(".value")).to_have_text("17.31")
    expect(first.locator(".orig")).to_have_text("MYR 55.00")
    expect(first.locator("img")).to_have_attribute("alt", "")
    expect(first).to_have_attribute("data-state", "ok")
    expect(second.locator(".no")).to_have_text("02")
    expect(second.locator(".value")).to_have_text("3.09")
    expect(second.locator(".orig")).to_have_text("IDR 44,000")
    expect(page.locator("#slipEmpty")).to_be_hidden()


def test_empty_slip_says_no_receipts_yet(page):
    expect(page.locator("#slip")).to_be_visible()
    expect(page.locator("#lines li")).to_have_count(0)
    expect(page.locator("#slipEmpty")).to_have_text(
        "No receipts yet. Each one prints here with its converted amount once it is read.")


def test_slip_lines_show_pending_incomplete_and_error_states(page, model):
    hold(page, "**/api/rates?currency=USD*")
    add(page, files(1, "a"), 1)
    model["reply"] = reply(amount=20, currency="USD")
    add(page, files(1, "b"), 2)
    model["reply"] = reply(amount=30, currency="INR")
    add(page, files(1, "c"), 3)
    model["reply"] = reply(amount=40, currency=None)
    add(page, files(1, "d"), 4)
    model["reply"] = reply(amount=None)
    add(page, files(1, "e"), 5)
    expect(page.locator("#lines li")).to_have_count(5)
    expect(line(page, 2)).to_have_attribute("data-state", "pending")
    expect(line(page, 2).locator(".value")).to_have_text("rate…")
    expect(line(page, 3)).to_have_attribute("data-state", "error")
    expect(line(page, 3).locator(".value")).to_have_text("no rate")
    expect(line(page, 3).locator(".orig")).to_have_text("INR 30.00")
    expect(line(page, 3).locator(".reason")).to_have_text("No Bank Indonesia rate. Remove it or convert by hand.")
    expect(line(page, 4)).to_have_attribute("data-state", "incomplete")
    expect(line(page, 4).locator(".value")).to_have_text("–")
    expect(line(page, 4).locator(".orig")).to_have_text("???")
    expect(line(page, 5).locator(".orig")).to_have_text("–")
    expect(line(page, 1).locator(".reason")).to_have_count(0)


def test_heading_names_the_month_and_the_employee(page, model):
    expect(page.locator("#slipMonth")).to_have_text("CLAIM")
    expect(page.locator("#slipWho")).to_have_text("EMPLOYEE · ID OFFICE")
    add(page, files(1), 1)
    expect(page.locator("#slipMonth")).to_have_text("CLAIM · OCT 2026")
    page.fill("#employee_name", "Alex Tan")
    page.select_option("#office", "SG")
    expect(page.locator("#slipWho")).to_have_text("ALEX TAN · SG OFFICE")
