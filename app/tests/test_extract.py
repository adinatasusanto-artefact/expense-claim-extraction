import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import main
import pdf_pages
import vision
from test_pdf import blank_pdf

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


def test_two_page_pdf_is_read_as_two_pngs_and_stored_as_one_picture(model, tmp_path):
    response = upload("ticket.pdf", blank_pdf(2), "application/pdf")
    assert response.status_code == 200
    body = response.json()
    assert (body["rendered_from_pdf"], body["pdf_pages_read"]) == (True, 2)
    assert len(model) == 1 and [media for media, _ in model[0]] == ["image/png", "image/png"]
    assert [Image.open(io.BytesIO(data)).size for _, data in model[0]] == [(400, 600), (400, 600)]
    assert [p.name for p in tmp_path.iterdir()] == [f"{body['receipt_id']}.png"]
    assert Image.open(tmp_path / f"{body['receipt_id']}.png").size == (400, 1200)
    image = client.get(body["image_url"])
    assert (image.status_code, image.headers["content-type"]) == (200, "image/png")


def test_one_page_pdf_sends_the_stored_png_whatever_its_name(model, tmp_path):
    body = upload("scan.jpg", blank_pdf(1), "image/jpeg").json()
    assert (body["rendered_from_pdf"], body["pdf_pages_read"]) == (True, 1)
    assert model == [[("image/png", (tmp_path / f"{body['receipt_id']}.png").read_bytes())]]


def test_long_pdf_is_read_up_to_its_third_page(model, tmp_path):
    body = upload("ticket.pdf", blank_pdf(5), "application/pdf").json()
    assert body["pdf_pages_read"] == 3
    assert len(model[0]) == 3
    assert Image.open(tmp_path / f"{body['receipt_id']}.png").size == (400, 1800)


def test_broken_pdf_is_refused_with_advice_and_nothing_is_stored(model, tmp_path):
    response = upload("ticket.pdf", b"%PDF-1.4 broken", "application/pdf")
    assert response.status_code == 422
    assert "upload that" in response.json()["detail"]
    assert model == []
    assert list(tmp_path.iterdir()) == []


def test_pdf_without_pages_is_refused_and_nothing_is_stored(model, tmp_path, monkeypatch):
    def no_pages(data):
        raise pdf_pages.PdfError("This PDF has no pages.")

    monkeypatch.setattr(pdf_pages, "render_pages", no_pages)
    response = upload("ticket.pdf", b"%PDF-1.4", "application/pdf")
    assert response.status_code == 422
    assert response.json()["detail"] == "This PDF has no pages."
    assert model == []
    assert list(tmp_path.iterdir()) == []


def test_jpeg_upload_is_sent_as_jpeg_and_stored_as_jpg(model, tmp_path):
    data = sample("receipt-05-taxi-idr.jpg")
    body = upload("taxi.jpg", data, "image/jpeg").json()
    assert body["rendered_from_pdf"] is False
    assert "pdf_pages_read" in body and body["pdf_pages_read"] is None
    assert model == [[("image/jpeg", data)]]
    assert [p.name for p in tmp_path.iterdir()] == [f"{body['receipt_id']}.jpg"]
