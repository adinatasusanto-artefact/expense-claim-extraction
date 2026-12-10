"""The page test harness itself: a real browser, the stubbed sources, and no way off the machine."""
import sys


def test_the_browser_reads_the_served_page_and_pytest_stays_free_of_playwright(page):
    assert page.text("h1") == "Expense Claim"
    assert "playwright" not in sys.modules


def test_a_request_off_the_loopback_address_is_blocked(page):
    js = "fetch('http://example.com/', {mode: 'no-cors'}).then(() => 'sent', () => 'failed')"
    assert page.eval(js) == "failed"
    assert page.blocked() == ["http://example.com/"]


def test_a_held_request_waits_until_released(page):
    page.hold(r"/api/health$")
    page.eval("window.answer = null; fetch('/api/health').then(r => { window.answer = r.status; }); 0")
    assert page.eval("window.answer") is None
    page.release(r"/api/health$")
    page.wait("window.answer === 200")


def test_the_rates_stub_serves_october_2026_and_inr_is_refused_without_a_lookup(page, bank_indonesia):
    myr = page.eval("fetch('/api/rates?currency=MYR&year=2026&month=10').then(r => r.json())")
    assert (myr["sell_rate_idr"], myr["days"]) == (4488.46, 22)
    assert page.eval("fetch('/api/rates?currency=INR&year=2026&month=10').then(r => r.status)") == 422
    assert bank_indonesia.calls == [("MYR", 2026, 10)]
