"""The claim routes: the stored-image lookup, POST /api/claims and POST /api/claim."""
import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app, base_url="http://127.0.0.1")
NO_IMAGE = "No stored image for this receipt; upload it again."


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
