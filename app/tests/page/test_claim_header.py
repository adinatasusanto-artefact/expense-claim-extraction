"""Part A of ticket RCP-3: the claim header form."""
import lists

LISTS_FAILED = "document.documentElement.dataset.lists === 'failed'"


def test_reimburse_in_follows_the_office_and_a_later_office_change_replaces_a_manual_choice(page):
    assert (page.value("#office"), page.value("#payout_currency")) == ("ID", "IDR")
    page.select("#office", "MY")
    assert page.value("#payout_currency") == "MYR"
    page.select("#office", "SG")
    assert page.value("#payout_currency") == "SGD"
    page.select("#payout_currency", "USD")
    page.select("#office", "ID")
    assert page.value("#payout_currency") == "IDR"


def test_reimburse_in_lists_the_15_currencies_in_order(page):
    assert page.options("#payout_currency") == ["SGD", "IDR", "MYR", "USD", "EUR", "GBP", "AUD", "JPY",
                                                "CNY", "HKD", "KRW", "PHP", "THB", "VND", "AED"]
    assert page.options("#office") == ["SG", "MY", "ID"]


def test_header_row_one_holds_the_employee_field_and_a_disabled_download(page):
    assert page.attr("#employee_name", "placeholder") == "Your full name"
    assert page.attr("#employee_name", "autocomplete") == "name"
    assert page.value("#employee_name") == ""
    assert not page.enabled("#downloadBtn")
    assert page.text("#downloadLabel") == "Download claim"
    assert page.count("header #health") == 1


def test_a_failed_list_shows_the_template_lists_error(browser, app_url, monkeypatch):
    def broken():
        raise RuntimeError("stubbed template failure")

    monkeypatch.setattr(lists, "template_lists", broken)
    page = browser.open(app_url, ready=False)
    try:
        page.wait(LISTS_FAILED)
        assert page.text("#status") == "Couldn't load the template lists. Is the app server still running?"
        assert "bad" in page.attr("#status", "class")
    finally:
        page.close()
