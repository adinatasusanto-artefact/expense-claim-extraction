import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main
import vision

client = TestClient(main.app, base_url="http://127.0.0.1")
SAMPLES = Path(__file__).resolve().parents[2] / "samples"
REPLY = json.dumps({"vendor": "Kopi Satu", "date": "2026-10-03", "amount": 18.5, "currency": "MYR",
                    "category": "Coffee", "country_of_booking": "Malaysia", "remarks": "Coffee at Kopi Satu"})


def stub_model(monkeypatch, reply):
    """Replaces the Gemini call; the real parser still reads the reply."""
    calls = []

    def fake(images, timeout=60):
        calls.append(images)
        return vision.parse_extraction_response(reply)

    monkeypatch.setattr(vision, "extract_receipt_images", fake)
    return calls


@pytest.fixture
def model(monkeypatch):
    return stub_model(monkeypatch, REPLY)


def upload(name, data, media_type, http=client):
    return http.post("/api/extract", files={"file": (name, data, media_type)})


def sample(name):
    return (SAMPLES / name).read_bytes()


def test_extract_returns_category_description_and_country(model):
    response = upload("cafe.png", sample("receipt-01-cafe-myr.png"), "image/png")
    assert response.status_code == 200
    body = response.json()
    assert (body["category"], body["description"], body["country_of_booking"]) == ("Coffee", "Meals", "Malaysia")
    assert "raw_response" not in body


def test_extract_refuses_an_invalid_category_with_422_naming_it(monkeypatch):
    stub_model(monkeypatch, '{"category": "Snacks"}')
    response = upload("cafe.png", sample("receipt-01-cafe-myr.png"), "image/png")
    assert response.status_code == 422
    assert response.json()["detail"].startswith("Model returned category 'Snacks'")


def test_extract_lets_a_reply_without_category_end_in_500(monkeypatch):
    stub_model(monkeypatch, "[1, 2]")
    quiet = TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False)
    assert upload("cafe.png", sample("receipt-01-cafe-myr.png"), "image/png", http=quiet).status_code == 500


def test_extract_without_a_key_answers_500_and_stores_nothing(model, monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    response = upload("cafe.png", sample("receipt-01-cafe-myr.png"), "image/png")
    assert response.status_code == 500
    assert response.json()["detail"] == "GEMINI_API_KEY is not set. Add it to app/.env."
    assert model == []
    assert list(tmp_path.iterdir()) == []
