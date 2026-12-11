import pytest
from fastapi.testclient import TestClient

import main
import vision

client = TestClient(main.app, base_url="http://127.0.0.1")
SAMPLES = main.APP_DIR.parent / "samples"
FIELDS = vision.ExtractedReceipt(
    "Kopi Satu", "2026-10-03", 18.5, "MYR", "Coffee at Kopi Satu",
    category="Coffee", description="Meals", country_of_booking="Malaysia")


@pytest.fixture
def stub(monkeypatch):
    calls = []

    def fake(images, timeout=60):
        calls.append(images)
        return FIELDS

    monkeypatch.setattr(vision, "extract_receipt_images", fake)
    return calls


def post_sample(name, media_type="image/png"):
    return client.post("/api/extract", files={"file": (name, (SAMPLES / name).read_bytes(), media_type)})


def test_extract_returns_category_description_and_country(stub):
    response = post_sample("receipt-01-cafe-myr.png")
    assert response.status_code == 200
    body = response.json()
    assert (body["category"], body["description"], body["country_of_booking"]) == ("Coffee", "Meals", "Malaysia")
    assert "raw_response" not in body


def test_invalid_category_is_422_naming_the_value(monkeypatch):
    def fail(images, timeout=60):
        raise vision.InvalidCategory("Model returned category 'Snacks', which is not one of the template's fixed values")

    monkeypatch.setattr(vision, "extract_receipt_images", fail)
    response = post_sample("receipt-01-cafe-myr.png")
    assert response.status_code == 422
    assert "'Snacks'" in response.json()["detail"]


def test_missing_key_is_500_before_the_upload_is_stored(monkeypatch, stub, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    response = post_sample("receipt-01-cafe-myr.png")
    assert response.status_code == 500
    assert response.json()["detail"] == vision.MISSING_KEY
    assert list(tmp_path.iterdir()) == []
    assert stub == []


def test_answer_without_category_is_500(monkeypatch):
    class Answer:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": '{"vendor": "x"}'}}]}

    monkeypatch.setattr(vision.requests, "post", lambda *a, **k: Answer())
    lenient = TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False)
    response = lenient.post("/api/extract", files={"file": ("a.png", b"x", "image/png")})
    assert response.status_code == 500
