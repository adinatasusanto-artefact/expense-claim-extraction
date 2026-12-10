"""Part C of ticket RCP-4: the Download action of the page."""
from io import BytesIO

import pytest
from PIL import Image

import main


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
