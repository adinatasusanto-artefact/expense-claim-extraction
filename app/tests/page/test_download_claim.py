"""Part C of ticket RCP-4: the Download action of the page."""
import base64
from http import HTTPStatus
from io import BytesIO

import pytest
from openpyxl import load_workbook
from PIL import Image

import main
import xlsx_writer

CLAIMS_SENT = "performance.getEntriesByType('resource').filter(e => e.name.endsWith('/api/claims')).length"
SAVED = "Alex-Tan-2026-10-2receipts.xlsx"
DONE = f"Downloaded {SAVED}. The claim stays here if you need to change something and download again."
NO_NAME = "Add your name in the header before downloading."
NOT_BUILT = "Couldn't build the claim file: "
READY = ("Download · 2 receipts", True, None)


@pytest.fixture(autouse=True)
def outputs(monkeypatch, tmp_path_factory):
    folder = tmp_path_factory.mktemp("claims") / "outputs"   # not created yet: the route makes it
    monkeypatch.setattr(main, "OUTPUTS_DIR", folder)
    return folder


def png(colour: str) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (40, 60), colour).save(buffer, "PNG")
    return buffer.getvalue()


def add_claim(shop, add_receipts) -> None:
    """Ticket criterion 13: MYR 55.00 and IDR 44,000, both dated 2026-10-05, as two different PNGs."""
    add_receipts({**shop, "amount": 55.0},
                 {**shop, "vendor": "Taxi Co", "currency": "IDR", "amount": 44000, "category": "Taxi"},
                 data=[png("white"), png("black")])


def test_claim_request_carries_the_header_and_every_row_in_claim_order(page, shop, add_receipts):
    add_claim(shop, add_receipts)
    page.fill("#employee_name", "  Alex Tan ")
    page.fill("#client", " Client A ")
    page.fill("#project", "   ")
    page.fill("#project_code", "PRJ-0001")
    page.select("#chargeable", "Yes to client")
    page.click("#claimPanel summary")
    page.fill("#validated_by", "")
    page.fill("#business_director", " Jo Lim ")
    body = page.eval("claimRequest()")
    first, second = (entry["receipt_id"] for entry in body["items"])
    assert (main.UPLOADS_DIR / f"{first}.png").read_bytes() == png("white")
    assert (main.UPLOADS_DIR / f"{second}.png").read_bytes() == png("black")
    shared = {"client": "Client A", "project": None, "project_code": "PRJ-0001", "chargeable": "Yes to client",
              "chargeable_other_entity": None}
    assert {k: v for k, v in body.items() if k != "items"} == {
        "employee_name": "Alex Tan", "office": "ID", "claim_month": "2026-10", "target_currency": "SGD",
        "payout_currency": "IDR", "validated_by": "", "business_director": "Jo Lim", "director": None}
    assert body["items"] == [
        {"receipt_id": first, "receipt_date": "2026-10-05", "description": "Meals", "country_of_booking": "Malaysia",
         "actual_currency": "MYR", "amount_actual": 55, "category": "Meal", "remarks": "Lunch at Shop", **shared},
        # The parser gives a Taxi receipt the description Transport and names the vendor in the remarks.
        {"receipt_id": second, "receipt_date": "2026-10-05", "description": "Transport",
         "country_of_booking": "Malaysia", "actual_currency": "IDR", "amount_actual": 44000, "category": "Taxi",
         "remarks": "Taxi Co: Lunch at Shop", **shared}]
    page.select("#chargeable", "Yes to other entity")
    page.fill("#chargeable_other_entity", " Entity B ")
    assert {e["chargeable_other_entity"] for e in page.eval("claimRequest()")["items"]} == {"Entity B"}
    page.select("#chargeable", "No")
    assert {e["chargeable_other_entity"] for e in page.eval("claimRequest()")["items"]} == {None}


def test_claim_request_sends_blank_optional_texts_as_null(page, shop, add_receipts):
    add_receipts({**shop, "country_of_booking": None})
    page.click('[aria-label^="Photo and remarks, No. 1"]')
    page.fill('[aria-label="Remarks, No. 1"]', "   ")
    entry = page.eval("claimRequest()")["items"][0]
    assert (entry["remarks"], entry["country_of_booking"], entry["chargeable"]) == (None, None, None)


@pytest.mark.parametrize(("header", "name"), [
    ('attachment; filename="Alex-Tan-2026-10-2receipts.xlsx"', "Alex-Tan-2026-10-2receipts.xlsx"),
    ("attachment; filename*=utf-8''Zo%C3%AB-Lim-2026-10-2receipts.xlsx", "Zoë-Lim-2026-10-2receipts.xlsx"),
    (None, "claim.xlsx"),
    ("attachment", "claim.xlsx"),
])
def test_download_name_reads_content_disposition_with_a_fallback(page, header, name):
    argument = "null" if header is None else repr(header)
    assert page.eval(f"downloadName({argument})") == name


def checked_claim(page, shop, add_receipts) -> None:
    add_claim(shop, add_receipts)
    page.click("#acceptAllBtn")
    page.expect_text("#downloadLabel", "Download · 2 receipts")


def download(page) -> tuple[str, bytes]:
    reply = page._call("download", sel="#downloadBtn")
    return reply["name"], base64.b64decode(reply["data"])


def button(page) -> tuple[str, bool, str | None]:
    return page.text("#downloadLabel"), page.enabled("#downloadBtn"), page.attr("#downloadBtn", "aria-busy")


def test_download_asks_for_the_name_then_saves_the_named_claim_file(page, shop, add_receipts, outputs):
    checked_claim(page, shop, add_receipts)
    page.click("#downloadBtn")
    page.expect_text("#status", NO_NAME)
    assert "bad" in page.attr("#status", "class")
    assert page.attr("#employee_name", "aria-invalid") == "true"
    assert page.focused() == "employee_name"
    page.fill("#employee_name", "   ")
    page.click("#downloadBtn")
    page.expect_text("#status", NO_NAME)
    assert page.eval(CLAIMS_SENT) == 0
    page.fill("#employee_name", "")
    page.type("#employee_name", "Alex Tan")
    assert page.attr("#employee_name", "aria-invalid") is None
    name, data = download(page)
    assert name == SAVED
    page.expect_text("#status", DONE)
    assert "bad" not in (page.attr("#status", "class") or "")
    assert page.eval(CLAIMS_SENT) == 1
    assert page.count("tr.receipt") == 2
    assert button(page) == READY
    assert page.focused() == "downloadBtn"
    assert (outputs / SAVED).read_bytes() == data


def test_downloaded_claim_totals_equal_the_slip(page, shop, add_receipts):
    checked_claim(page, shop, add_receipts)
    page.type("#employee_name", "Alex Tan")
    _, data = download(page)
    wb = load_workbook(BytesIO(data))
    ex, gl = wb["Expenses"], wb["Expenses_for_Glints"]
    assert (ex["D3"].value, ex["D4"].value) == ("IDR", "October")
    assert (ex["G66"].value, gl["H66"].value) == ("=SUM(G2:G65)", "=SUM(H12:H65)")
    assert ex["G12"].value == '=IF(E12="","",F12/INDEX($I$2:$I$9,MATCH(E12,$H$2:$H$9,0)))'
    assert gl["H12"].value == '=IF(G12="","",G12*INDEX(Expenses!$I$2:$I$9,MATCH("IDR",Expenses!$H$2:$H$9,0)))'
    assert len(wb["Receipt"]._images) == 2
    rates = {ex[f"H{r}"].value: ex[f"I{r}"].value for r in range(2, 10) if ex[f"H{r}"].value}
    sgd = [ex[f"F{r}"].value / rates[ex[f"E{r}"].value] for r in (12, 13)]     # G12, G13 as Excel computes them
    assert f"{sum(sgd):,.2f}" == "20.40" == page.text("#total")
    assert f"{sum(value * rates['IDR'] for value in sgd):,.2f}" == "290,865.30"   # Glints H66


def test_download_is_busy_while_the_claim_builds_and_starts_once(page, shop, add_receipts):
    checked_claim(page, shop, add_receipts)
    page.type("#employee_name", "Alex Tan")
    page.hold(r"/api/claims$")
    page.click("#downloadBtn")
    busy = ("Building claim…", False, "true")
    page.expect_text("#downloadLabel", busy[0])
    assert button(page) == busy
    assert page.text("#status") == "Building the claim file for 2 receipt(s)…"
    assert page.count("#status progress") == 1
    page.type("#employee_name", "x")
    page.eval("downloadClaim()")
    assert button(page) == busy
    page.release(r"/api/claims$")
    page.expect_text("#status", DONE)
    assert page.eval(CLAIMS_SENT) == 1
    assert button(page) == READY


def test_a_failed_build_names_the_cause_and_restores_the_button(page, shop, add_receipts, monkeypatch):
    def failing(*args, **kwargs):
        raise RuntimeError("stubbed writer failure")

    def expect_failure(text):
        page.expect_text("#status", NOT_BUILT + text)
        assert "bad" in page.attr("#status", "class")
        assert page.count("tr.receipt") == 2

    checked_claim(page, shop, add_receipts)
    page.type("#employee_name", "Alex Tan")
    monkeypatch.setattr(xlsx_writer, "write_claims", failing)
    page.click("#downloadBtn")
    expect_failure("Could not build the claim file: stubbed writer failure")
    assert button(page) == READY
    page.eval("window.realFetch = window.fetch; window.fetch = () => Promise.reject(new TypeError('Failed to fetch')); 0")
    page.click("#downloadBtn")
    expect_failure("Failed to fetch")
    assert button(page) == READY
    page.eval("window.fetch = window.realFetch; 0")
    page.fill('[aria-label="Amount, No. 1"]', "")
    page.eval("downloadClaim()")
    expect_failure(HTTPStatus(422).phrase)  # the framework's detail is a list, so the status text is shown


def test_download_without_a_claim_month_asks_for_the_dates(page, shop, add_receipts):
    checked_claim(page, shop, add_receipts)
    page.type("#employee_name", "Alex Tan")
    for number in (1, 2):
        page.fill(f'[aria-label="Date, No. {number}"]', "")
    page.eval("downloadClaim()")
    page.expect_text("#status", "Add the receipt dates first: the claim month comes from them.")
    assert "bad" in page.attr("#status", "class")
    assert page.eval(CLAIMS_SENT) == 0
