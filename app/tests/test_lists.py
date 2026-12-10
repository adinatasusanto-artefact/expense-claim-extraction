import hashlib

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

import lists
import main

client = TestClient(main.app, base_url="http://127.0.0.1")


@pytest.fixture
def fresh_lists():
    lists.template_lists.cache_clear()
    yield
    lists.template_lists.cache_clear()


def _cell(sheet, ref):
    workbook = load_workbook(lists.TEMPLATE_PATH, read_only=True, data_only=True)
    try:
        return workbook[sheet][ref].value
    finally:
        workbook.close()


def _validation_list(sheet, ref):
    workbook = load_workbook(lists.TEMPLATE_PATH)
    try:
        for validation in workbook[sheet].data_validations.dataValidation:
            if ref in validation.sqref:
                return validation.formula1.strip('"').split(",")
    finally:
        workbook.close()
    raise AssertionError(f"no data validation covers {sheet}!{ref}")


def _stripped(sheet, ref):
    value = _cell(sheet, ref)
    return "" if value is None else str(value).strip()


def test_categories_mirror_the_template_list_without_spaces():
    assert lists.CATEGORIES == [str(_cell("Lists", f"B{row}")).strip() for row in range(2, 31)]
    assert len(lists.CATEGORIES) == 29
    assert lists.CATEGORIES[27] == "Stationery"


def test_countries_and_chargeable_options_equal_the_template_validations():
    assert _validation_list("Expenses", "D12") == lists.COUNTRIES_OF_BOOKING
    assert _validation_list("Expenses", "L12") == lists.CHARGEABLE_OPTIONS == [
        "Yes to client", "Yes to other entity", "No"]


def test_office_currency_maps_each_office():
    assert lists.OFFICE_CURRENCY == {"ID": "IDR", "MY": "MYR", "SG": "SGD"}


_SPECIAL = {"Taxi": "Transport", "Transportation fee": "Transport", "Travel": "Transport",
            "Meal": "Meals", "Food": "Meals", "Coffee": "Meals"}


@pytest.mark.parametrize("category", lists.CATEGORIES)
def test_description_follows_the_category(category):
    assert lists.description_for(category) == _SPECIAL.get(category, category)


def test_template_lists_read_the_real_template(fresh_lists):
    result = lists.template_lists()
    assert _stripped("Lists", "D2") in result.clients
    assert _stripped("Lists", "E2") in result.projects
    assert len(set(result.clients)) == len(result.clients)
    assert len(set(result.projects)) == len(result.projects)
    assert result.validated_by == _stripped("Expenses", "C68")


def test_template_lists_strip_skip_empty_cells_and_drop_duplicates(tmp_path, monkeypatch, fresh_lists):
    workbook = Workbook()
    workbook.active.title = "Expenses"
    workbook["Expenses"]["C68"] = "  Team Lead "
    sheet = workbook.create_sheet("Lists")
    rows = [(" Client A ", "Project A"), (None, ""), ("Client B", "Project A"), ("Client A", " Project B"), ("  ", None)]
    for row, (client, project) in enumerate(rows, start=2):
        sheet[f"D{row}"], sheet[f"E{row}"] = client, project
    workbook.save(tmp_path / "template.xlsx")
    monkeypatch.setattr(lists, "TEMPLATE_PATH", tmp_path / "template.xlsx")
    assert lists.template_lists() == lists.TemplateLists(
        clients=("Client A", "Client B"), projects=("Project A", "Project B"), validated_by="Team Lead")


def test_template_is_read_once_in_read_only_mode_and_closed(monkeypatch, fresh_lists):
    calls, closed = [], []
    real = lists.load_workbook

    def spy(*args, **kwargs):
        workbook = real(*args, **kwargs)
        calls.append(kwargs)
        close = workbook.close
        workbook.close = lambda: closed.append(True) or close()
        return workbook

    monkeypatch.setattr(lists, "load_workbook", spy)
    first = lists.template_lists()
    assert lists.template_lists() is first
    assert calls == [{"read_only": True, "data_only": True}]
    assert closed == [True]


def test_categories_endpoint_returns_the_29_categories():
    response = client.get("/api/categories")
    assert response.status_code == 200
    body = response.json()
    assert body == lists.CATEGORIES
    assert (body[0], body[13], body[27], body[28]) == ("Supplies", "Meal", "Stationery", "Office equipment")


def test_countries_and_chargeable_options_endpoints_keep_the_template_order():
    assert client.get("/api/countries").json() == lists.COUNTRIES_OF_BOOKING
    assert client.get("/api/chargeable-options").json() == ["Yes to client", "Yes to other entity", "No"]


def test_lists_endpoint_returns_office_currency_and_a_description_per_category():
    body = client.get("/api/lists").json()
    assert body["office_currency"] == {"ID": "IDR", "MY": "MYR", "SG": "SGD"}
    descriptions = body["descriptions"]
    assert set(descriptions) == set(lists.CATEGORIES) and len(descriptions) == 29
    assert (descriptions["Taxi"], descriptions["Coffee"], descriptions["Hotel"], descriptions["Software"]) == (
        "Transport", "Meals", "Hotel", "Software")


def test_lists_endpoint_returns_the_template_clients_and_projects(fresh_lists):
    body = client.get("/api/lists").json()
    assert _stripped("Lists", "D2") in body["clients"]
    assert _stripped("Lists", "E2") in body["projects"]
    assert len(set(body["clients"])) == len(body["clients"])
    assert len(set(body["projects"])) == len(body["projects"])
    assert body["validated_by"] == _stripped("Expenses", "C68")


def test_reading_every_list_leaves_the_template_bytes_unchanged(fresh_lists):
    before = hashlib.sha256(lists.TEMPLATE_PATH.read_bytes()).hexdigest()
    for path in ["/api/categories", "/api/countries", "/api/chargeable-options", "/api/lists", "/api/lists"]:
        assert client.get(path).status_code == 200
    assert hashlib.sha256(lists.TEMPLATE_PATH.read_bytes()).hexdigest() == before
