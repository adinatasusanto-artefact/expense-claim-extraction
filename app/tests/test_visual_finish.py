"""RCP-6: the page's finished look, checked in headless Chrome through computed styles."""
import pytest
from playwright.sync_api import expect

from test_rate_slip import two_receipt_claim

TOKENS = {
    "--brand": "#0E1737", "--ink": "#0E1737", "--ink-hover": "#1B2550", "--accent": "#FF6436",
    "--surface": "#FFFFFF", "--canvas": "#F4F5F8", "--subtle": "#EEF0F5", "--line": "#E2E5EC",
    "--line-strong": "#8B92A8", "--muted": "#5A6178", "--on-brand": "#FFFFFF",
    "--on-brand-muted": "#AEB4C8", "--danger": "#B42318", "--danger-on-brand": "#FCA5A5",
    "--warning": "#B54708", "--success": "#6CE9A6",
}


def style(page, selector, prop):
    return page.evaluate("([s, p]) => getComputedStyle(document.querySelector(s))[p]", [selector, prop])


@pytest.mark.parametrize("name,value", TOKENS.items())
def test_root_tokens_match_ticket(page, name, value):
    got = page.evaluate("n => getComputedStyle(document.documentElement).getPropertyValue(n).trim()", name)
    assert got == value


def test_body_and_band_colours(page):
    assert style(page, "body", "backgroundColor") == "rgb(244, 245, 248)"
    assert style(page, "header", "backgroundColor") == "rgb(14, 23, 55)"
