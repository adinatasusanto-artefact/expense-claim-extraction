import inspect

import pytest
from fastapi.testclient import TestClient

import bi_rates
import main

client = TestClient(main.app, base_url="http://127.0.0.1")
BASIS = "Bank Indonesia Kurs Transaksi, Sell, highest daily rate in the claim month"


def test_rates_returns_the_september_sgd_rate_for_a_lower_case_code():
    response = client.get("/api/rates", params={"currency": "sgd", "year": 2026, "month": 9})
    assert response.status_code == 200
    assert response.json() == {"currency": "SGD", "year": 2026, "month": 9, "sell_rate_idr": 14143.4,
                               "days": 22, "basis": BASIS, "rule": "max"}


def test_rates_route_is_a_plain_def_for_the_sync_playwright_api():
    assert not inspect.iscoroutinefunction(main.rates)


@pytest.mark.parametrize("currency", ["IDR", "idr", " Idr "])
def test_rates_answers_idr_with_1_and_no_lookup(monkeypatch, currency):
    def no_lookup(*args, **kwargs):
        raise AssertionError("IDR must not call daily_sell_rates")

    monkeypatch.setattr(bi_rates, "daily_sell_rates", no_lookup)
    response = client.get("/api/rates", params={"currency": currency, "year": 2026, "month": 9})
    assert response.status_code == 200
    assert response.json() == {"currency": "IDR", "year": 2026, "month": 9, "sell_rate_idr": 1.0,
                               "days": None, "basis": BASIS, "rule": "max"}


def test_rates_resolves_the_rm_alias_to_myr():
    response = client.get("/api/rates", params={"currency": "rm", "year": 2026, "month": 9})
    assert response.status_code == 200
    body = response.json()
    assert (body["currency"], body["sell_rate_idr"], body["days"]) == ("MYR", 4436.59, 22)


def test_rates_refuses_inr_with_422_and_the_manual_rate_text():
    response = client.get("/api/rates", params={"currency": "INR", "year": 2026, "month": 9})
    assert response.status_code == 422
    assert response.json()["detail"] == "Bank Indonesia Kurs Transaksi does not quote 'INR'; enter its rate manually."


def test_rates_answers_502_with_the_reason_when_the_lookup_fails(monkeypatch):
    def page_is_down(*args, **kwargs):
        raise RuntimeError("the page is down")

    monkeypatch.setattr(bi_rates, "daily_sell_rates", page_is_down)
    response = client.get("/api/rates", params={"currency": "usd", "year": 2026, "month": 9})
    assert response.status_code == 502
    assert response.json()["detail"] == "Could not read Bank Indonesia's usd rate for 2026-09: the page is down"


def test_rates_answers_502_for_a_month_that_does_not_exist():
    response = client.get("/api/rates", params={"currency": "SGD", "year": 2026, "month": 13})
    assert response.status_code == 502
    assert response.json()["detail"].startswith("Could not read Bank Indonesia's SGD rate for 2026-13: ")
