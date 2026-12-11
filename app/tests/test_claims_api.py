"""RCP-5 part C: the stored-image lookup and the claim endpoints. No network, synthetic data."""
import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app, base_url="http://127.0.0.1")


@pytest.mark.parametrize("receipt_id", ["*", "a[b]", "a" * 65])
def test_image_route_rejects_unsafe_ids(receipt_id, tmp_path):
    (tmp_path / "abc.png").write_bytes(b"png-bytes")
    (tmp_path / f"{'a' * 65}.png").write_bytes(b"png-bytes")
    assert client.get(f"/api/receipts/{receipt_id}/image").status_code == 404


def test_short_id_image_is_served(tmp_path):
    (tmp_path / "abc-1.png").write_bytes(b"png-bytes")
    response = client.get("/api/receipts/abc-1/image")
    assert response.status_code == 200
    assert response.content == b"png-bytes"
