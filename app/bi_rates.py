"""Bank Indonesia Kurs Transaksi Sell rates, in IDR per 1 unit of a currency."""
from __future__ import annotations

import calendar
from datetime import date, datetime

SUPPORTED_CURRENCIES = {
    "AED", "AUD", "BND", "CAD", "CHF", "CNH", "CNY", "DKK", "EUR", "GBP",
    "HKD", "JPY", "KRW", "KWD", "LAK", "MYR", "NOK", "NZD", "PGK", "PHP",
    "SAR", "SEK", "SGD", "THB", "USD", "VND",
}
ALIASES = {"RM": "MYR"}        # the template's currency dropdown offers RM
QUOTE_UNITS = {"JPY": 100}     # Bank Indonesia quotes JPY per 100 yen

SOURCE_URL = "https://www.bi.go.id/en/statistik/informasi-kurs/transaksi-bi/Default.aspx"
_WEB_PART = "#ctl00_ctl51_g_77b72e89_2f08_4fc3_9f8f_abc02ffe7737_ctl00_"
_CURRENCY_SELECT = _WEB_PART + "ddlmatauang1"
_SEARCH_BUTTON = _WEB_PART + "btnSearch1"
_PAGE_TIMEOUT_MS = 30_000
_SETTLE_MS = 300
_SET_PERIOD_TO_RANGE = """el => {
    el.value = 'range';
    el.dispatchEvent(new Event('change', {bubbles: true}));
}"""
_SET_DATE = "(el, day) => el._flatpickr.setDate(new Date(day[0], day[1] - 1, day[2]), true)"
_READ_SELL_CHART = """() => {
    const chart = (window.Highcharts ? window.Highcharts.charts : [])
        .find(c => c && c.series && c.series.length);
    if (!chart) return null;
    const sell = chart.series.find(s => /sell/i.test(s.name));
    return {
        categories: chart.xAxis[0].categories,
        sell: sell ? sell.data.map(point => point.y) : null,
    };
}"""


class UnsupportedCurrency(ValueError):
    """Bank Indonesia does not quote this currency."""


def normalize_currency(currency: str) -> str:
    code = currency.upper()
    code = ALIASES.get(code, code)
    if code not in SUPPORTED_CURRENCIES:
        raise UnsupportedCurrency(
            f"Bank Indonesia Kurs Transaksi does not quote '{currency}'; enter its rate manually."
        )
    return code


def parse_chart_data(data: dict, code: str = "") -> dict[date, float]:
    unit = QUOTE_UNITS.get(code, 1)
    rates = {
        datetime.strptime(category, "%b %d, %Y").date(): value / unit
        for category, value in zip(data["categories"], data["sell"])
    }
    return dict(sorted(rates.items()))


def _require_sell_chart(data: dict | None, code: str, year: int, month: int) -> dict:
    if not data or data.get("sell") is None:
        raise RuntimeError(
            f"Bank Indonesia's page returned no chart for {code} {year:04d}-{month:02d}; "
            "its page structure may have changed since this module was written."
        )
    return data


def fetch_daily_sell_rates(currency: str, year: int, month: int, headless: bool = False) -> dict[date, float]:
    """Reads the month's Sell series from Bank Indonesia's page. `currency` is a normalized code.

    The site's firewall resets headless and bundled-Chromium connections, so this drives the
    installed Google Chrome with a visible window.
    """
    last_day = calendar.monthrange(year, month)[1]
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=headless)
        try:
            page = browser.new_page()
            page.goto(SOURCE_URL, wait_until="networkidle", timeout=_PAGE_TIMEOUT_MS)
            page.eval_on_selector("#selectPeriod", _SET_PERIOD_TO_RANGE)
            page.wait_for_timeout(_SETTLE_MS)
            page.select_option(_CURRENCY_SELECT, label=currency)
            page.wait_for_timeout(_SETTLE_MS)
            page.eval_on_selector("#txtFrom", _SET_DATE, [year, month, 1])
            page.eval_on_selector("#txtTo", _SET_DATE, [year, month, last_day])
            page.wait_for_timeout(_SETTLE_MS)
            with page.expect_navigation(wait_until="networkidle", timeout=_PAGE_TIMEOUT_MS):
                page.click(_SEARCH_BUTTON)
            data = page.evaluate(_READ_SELL_CHART)
        finally:
            browser.close()
    return parse_chart_data(_require_sell_chart(data, currency, year, month), currency)
