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


def test_chargeable_offers_not_set_then_the_served_values(page):
    assert page.options("#chargeable") == ["Not set", "Yes to client", "Yes to other entity", "No"]
    assert page.attr("#chargeable option", "value") == ""


def test_which_entity_shows_only_for_the_other_entity_value(page):
    assert not page.visible("#otherWrap")
    page.select("#chargeable", 2)
    assert page.visible("#otherWrap")
    page.select("#chargeable", "Yes to client")
    assert not page.visible("#otherWrap")
    page.select("#chargeable", 2)
    page.select("#chargeable", "No")
    assert not page.visible("#otherWrap")


def test_client_and_project_suggest_the_served_names_and_accept_any_typed_name(page):
    served = page.eval("fetch('/api/lists').then(r => r.json())")
    assert page.eval("[...document.getElementById('client').list.options].map(o => o.value)") == served["clients"]
    assert page.eval("[...document.getElementById('project').list.options].map(o => o.value)") == served["projects"]
    assert "Client Z" not in served["clients"] and "Project Z" not in served["projects"]
    for field, name in [("#client", "Client B"), ("#client", "Client Z"), ("#project", "Project B"),
                        ("#project", "Project Z")]:
        page.fill(field, name)
        page.press(field, "Tab")
        assert page.value(field) == name


def test_same_on_every_receipt_fields_carry_their_rules(page):
    assert page.text("header fieldset legend") == "Same on every receipt"
    placeholders = {"#client": "Client name", "#project": "Project name", "#project_code": "Project code",
                    "#chargeable_other_entity": "Entity name"}
    for field, placeholder in placeholders.items():
        assert page.attr(field, "placeholder") == placeholder
        assert page.attr(field, "autocomplete") == "off"
    assert page.attr("#project_code", "spellcheck") == "false"


def test_sign_off_status_follows_the_two_approver_fields(page):
    assert page.attr("#claimPanel", "open") is None
    assert page.text("#claimSummary") == "Business Director and Director not set"
    page.click("#claimPanel summary")
    page.fill("#business_director", "Sam Lee")
    assert page.text("#claimSummary") == "Director not set"
    page.fill("#director", "Jo Lim")
    assert page.text("#claimSummary") == "approvers set"
    page.fill("#business_director", "")
    assert page.text("#claimSummary") == "Business Director not set"


def test_validated_by_is_filled_from_the_template(browser, app_url, monkeypatch):
    monkeypatch.setattr(lists, "template_lists", lambda: lists.TemplateLists((), (), "Sam Lee"))
    page = browser.open(app_url)
    try:
        assert page.value("#validated_by") == "Sam Lee"
    finally:
        page.close()


def test_sign_off_panel_is_summarised_as_sign_off(page):
    assert page.text("#claimPanel summary").startswith("Sign-off")
