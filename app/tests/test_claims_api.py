"""The claim routes: the stored-image lookup, POST /api/claims and POST /api/claim."""
import inspect
import threading
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image as PILImage

import lists
import main
import xlsx_writer

client = TestClient(main.app, base_url="http://127.0.0.1")
NO_IMAGE = "No stored image for this receipt; upload it again."
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
BAD_CATEGORY = f"'Not A Real Category' is not one of the template's fixed categories: {lists.CATEGORIES}"
BAD_CHARGEABLE = f"'Maybe' is not one of the template's fixed Chargeable? values: {lists.CHARGEABLE_OPTIONS}"
BAD_DATE = "date must be YYYY-MM-DD"
BUILD_FAILED = "Could not build the claim file: "


@pytest.fixture(autouse=True)
def outputs(monkeypatch, tmp_path_factory):
    folder = tmp_path_factory.mktemp("claims") / "outputs"   # not created yet: the route makes it
    monkeypatch.setattr(main, "OUTPUTS_DIR", folder)
    return folder


def stored(receipt_id: str) -> str:
    PILImage.new("RGB", (30, 40), "white").save(main.UPLOADS_DIR / f"{receipt_id}.jpg", "JPEG")
    return receipt_id


def item(receipt_id, **fields):
    return {"receipt_id": receipt_id, "receipt_date": "2026-09-01", "description": "Item",
            "actual_currency": "SGD", "amount_actual": 1.0, "category": "Coffee", **fields}


def claims_body(items, **fields):
    return {"employee_name": "Alex Tan", "office": "SG", "claim_month": "2026-09", "items": items, **fields}


def not_found(receipt_id: str) -> str:
    return f"Receipt image not found for {receipt_id}; upload it again."


@pytest.mark.parametrize(("receipt_id", "decoy"), [("*", "stored-1.png"), ("a[b]", "ab.png"),
                                                   ("a" * 65, "a" * 65 + ".png")])
def test_image_route_finds_nothing_for_ids_outside_the_rule(receipt_id, decoy):
    (main.UPLOADS_DIR / decoy).write_bytes(b"png-bytes")
    response = client.get(f"/api/receipts/{receipt_id}/image")
    assert (response.status_code, response.json()["detail"]) == (404, NO_IMAGE)


@pytest.mark.parametrize("receipt_id", ["receipt-1", "b" * 64])
def test_image_route_serves_an_id_of_letters_digits_and_hyphens(receipt_id):
    (main.UPLOADS_DIR / f"{receipt_id}.png").write_bytes(b"png-bytes")
    response = client.get(f"/api/receipts/{receipt_id}/image")
    assert (response.status_code, response.content) == (200, b"png-bytes")


def test_image_route_serves_the_first_match_in_sorted_order():
    (main.UPLOADS_DIR / "x.png").write_bytes(b"png-bytes")
    (main.UPLOADS_DIR / "x.jpg").write_bytes(b"jpg-bytes")
    assert client.get("/api/receipts/x/image").content == b"jpg-bytes"


def test_claims_returns_the_named_workbook_with_every_receipt(outputs):
    items = [item(stored(f"r-{i}"), description=f"Item {i}") for i in range(3)]
    response = client.post("/api/claims", json=claims_body(items))
    assert response.status_code == 200
    assert response.headers["content-type"] == XLSX
    assert response.headers["content-disposition"] == 'attachment; filename="Alex-Tan-2026-09-3receipts.xlsx"'
    wb = load_workbook(BytesIO(response.content))
    assert [wb["Expenses"][f"A{r}"].value for r in (12, 13, 14)] == [1, 2, 3]
    assert [wb["Expenses"][f"C{r}"].value for r in (12, 13, 14)] == ["Item 0", "Item 1", "Item 2"]
    assert len(wb["Receipt"]._images) == 3
    assert (outputs / "Alex-Tan-2026-09-3receipts.xlsx").read_bytes() == response.content


def test_claims_passes_the_header_fields_to_the_file():
    body = claims_body([item(stored("r-1"), client="Client A", remarks="Note")], payout_currency="MYR",
                       validated_by="Sam Lee", business_director="Jo Lim", director="Kim Park")
    ws = load_workbook(BytesIO(client.post("/api/claims", json=body).content))["Expenses"]
    assert [ws[cell].value for cell in ("D2", "D3", "D4", "D5", "C68", "B75", "D75", "I12", "N12")] == [
        "Alex Tan", "MYR", "September", "SG", "Sam Lee", "Jo Lim", "Kim Park", "Client A", "Note"]


# Each case is (the request body, built once its images are stored; the status; the detail).
CHECKS = {
    "no items": (lambda: claims_body([]), 422, "At least one receipt is required."),
    "no items, bad month": (lambda: claims_body([], claim_month="September"), 422,
                            "At least one receipt is required."),
    "month 13": (lambda: claims_body([item(stored("r-1"))], claim_month="2026-13"), 422,
                 "claim_month must be YYYY-MM: claim month must be 1-12, got 13"),
    "unknown id": (lambda: claims_body([item("not-uploaded-1")]), 404, not_found("not-uploaded-1")),
    "wildcard id": (lambda: claims_body([item(stored("stored-1") and "*")]), 404, not_found("*")),
    "unknown id, bad date": (lambda: claims_body([item("not-uploaded-1", receipt_date="not-a-date")]), 404,
                             not_found("not-uploaded-1")),
    "bad date": (lambda: claims_body([item(stored("r-1"), receipt_date="not-a-date")]), 422, BAD_DATE),
    "bad date, then unknown id": (
        lambda: claims_body([item(stored("r-1"), receipt_date="not-a-date"), item("not-uploaded-1")]), 422, BAD_DATE),
    "bad category": (lambda: claims_body([item(stored("r-1"), category="Not A Real Category")]), 422, BAD_CATEGORY),
    "bad chargeable": (lambda: claims_body([item(stored("r-1"), chargeable="Maybe")]), 422, BAD_CHARGEABLE),
}


@pytest.mark.parametrize("case", CHECKS)
def test_claims_answers_each_check_with_its_status_and_text(case, outputs):
    build, status, detail = CHECKS[case]
    response = client.post("/api/claims", json=build())
    assert (response.status_code, response.json()["detail"]) == (status, detail)
    assert not outputs.exists() or list(outputs.iterdir()) == []


def test_claims_names_a_month_that_is_no_year_and_month():
    response = client.post("/api/claims", json=claims_body([item(stored("r-1"))], claim_month="September"))
    assert response.status_code == 422
    assert response.json()["detail"].startswith("claim_month must be YYYY-MM: ")


def test_claims_leaves_a_missing_field_to_the_framework():
    body = claims_body([item(stored("r-1"))])
    del body["office"]
    response = client.post("/api/claims", json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "office"]


def test_claims_answers_500_when_the_writer_fails(outputs):
    def detail_of(body):
        response = client.post("/api/claims", json=body)
        assert response.status_code == 500
        assert list(outputs.glob(".claim-*")) == [] and list(outputs.glob("*.xlsx")) == []
        return response.json()["detail"]

    assert detail_of(claims_body([item(stored("r-1"), actual_currency="INR")])) == (
        BUILD_FAILED + "Bank Indonesia Kurs Transaksi does not quote 'INR'; enter its rate manually.")
    assert detail_of(claims_body([item("r-1")] * 55)) == (
        BUILD_FAILED + "55 claims exceed the template's data range (rows 12-65, 54 max)")
    (main.UPLOADS_DIR / "text.png").write_bytes(b"text")
    assert detail_of(claims_body([item("text")])).startswith(BUILD_FAILED)


def test_two_claims_with_the_same_name_never_overlap(outputs, monkeypatch):
    stored("r-1")
    original = xlsx_writer.write_claims
    guard, overlapped = threading.Lock(), threading.Event()
    state = {"active": 0, "calls": 0}

    def watched(*args, **kwargs):
        with guard:
            state["active"] += 1
            state["calls"] += 1
            first = state["calls"] == 1
            if state["active"] > 1:
                overlapped.set()
        try:
            if first:
                overlapped.wait(timeout=1)  # room for a second, unlocked writer to enter
            return original(*args, **kwargs)
        finally:
            with guard:
                state["active"] -= 1

    monkeypatch.setattr(xlsx_writer, "write_claims", watched)
    replies = {}

    def post(description):
        own_client = TestClient(main.app, base_url="http://127.0.0.1")
        replies[description] = own_client.post("/api/claims", json=claims_body([item("r-1", description=description)]))

    threads = [threading.Thread(target=post, args=(description,)) for description in ("First", "Second")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert not overlapped.is_set()
    assert state["calls"] == 2
    for description, response in replies.items():
        assert response.status_code == 200
        assert load_workbook(BytesIO(response.content))["Expenses"]["C12"].value == description
    assert [path.name for path in outputs.iterdir()] == ["Alex-Tan-2026-09-1receipts.xlsx"]


def test_a_name_outside_ascii_is_sent_as_filename_star(outputs):
    response = client.post("/api/claims", json=claims_body([item(stored("r-1"))], employee_name="Zoë Lim"))
    assert response.headers["content-disposition"] == (
        "attachment; filename*=utf-8''Zo%C3%AB-Lim-2026-09-1receipts.xlsx")
    assert (outputs / "Zoë-Lim-2026-09-1receipts.xlsx").exists()


def test_claim_routes_are_plain_def_and_outputs_exists():
    assert not inspect.iscoroutinefunction(main.post_claims)
    assert (main.APP_DIR / "outputs").is_dir()


def claim_body(receipt_id, **fields):
    return {**item(receipt_id), "employee_name": "Alex Tan", "office": "ID", **fields}


def test_single_claim_takes_its_month_from_the_receipt_and_its_payout_from_the_office(outputs):
    receipt_id = stored("0f1e2d3c-aaaa")
    response = client.post("/api/claim", json=claim_body(receipt_id, receipt_date="2026-09-01"))
    assert (response.status_code, response.headers["content-type"]) == (200, XLSX)
    assert response.headers["content-disposition"] == 'attachment; filename="Alex-Tan-2026-09-0f1e2d3c.xlsx"'
    wb = load_workbook(BytesIO(response.content))
    assert (wb["Expenses"]["D4"].value, wb["Expenses"]["D3"].value) == ("September", "IDR")
    assert len(wb["Receipt"]._images) == 1
    assert (outputs / "Alex-Tan-2026-09-0f1e2d3c.xlsx").read_bytes() == response.content


def test_single_claim_answers_404_422_and_500():
    def answer(body):
        response = client.post("/api/claim", json=body)
        return response.status_code, response.json()["detail"]

    assert answer(claim_body("not-uploaded-1")) == (404, not_found("not-uploaded-1"))
    assert answer(claim_body(stored("r-1"), receipt_date="not-a-date")) == (422, BAD_DATE)
    assert answer(claim_body("r-1", category="Not A Real Category")) == (422, BAD_CATEGORY)
    status, detail = answer(claim_body("r-1", actual_currency="INR"))
    assert status == 500 and detail.startswith(BUILD_FAILED)


def test_single_claim_route_is_a_plain_def():
    assert not inspect.iscoroutinefunction(main.post_claim)


@pytest.mark.parametrize(("employee_name", "saved"), [
    ("../x/Alex Tan", "..-x-Alex-Tan-2026-09-1receipts.xlsx"),
    ("Alex\\Tan", "Alex-Tan-2026-09-1receipts.xlsx"),
    ("Alex\tTan", "Alex-Tan-2026-09-1receipts.xlsx"),
    ("Alex\x7fTan\n", "Alex-Tan--2026-09-1receipts.xlsx"),
])
def test_a_name_with_path_characters_stays_inside_the_outputs_folder(outputs, employee_name, saved):
    response = client.post("/api/claims", json=claims_body([item(stored("r-1"))], employee_name=employee_name))
    assert response.status_code == 200
    assert response.headers["content-disposition"] == f'attachment; filename="{saved}"'
    assert [p.name for p in outputs.iterdir()] == [saved]
    assert not (outputs.parent / "x").exists()


def test_a_single_claim_name_with_path_characters_stays_inside_the_outputs_folder(outputs):
    response = client.post("/api/claim", json=claim_body(stored("0f1e2d3c-aaaa"), employee_name="/tmp/x"))
    assert response.status_code == 200
    assert [p.name for p in outputs.iterdir()] == ["-tmp-x-2026-09-0f1e2d3c.xlsx"]
