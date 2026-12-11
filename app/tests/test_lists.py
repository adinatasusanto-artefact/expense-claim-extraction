import hashlib

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

import lists
import main

client = TestClient(main.app, base_url="http://127.0.0.1")


def _template_column(sheet, column, first_row, last_row):
    wb = load_workbook(lists.TEMPLATE_PATH, read_only=True)
    try:
        return [row[0] for row in wb[sheet].iter_rows(
            min_row=first_row, max_row=last_row, min_col=column, max_col=column, values_only=True)]
    finally:
        wb.close()


def test_categories_mirror_the_template_list_without_trailing_spaces():
    template = [str(v).strip() for v in _template_column("Lists", 2, 2, 30)]
    assert template == lists.CATEGORIES
    assert len(lists.CATEGORIES) == 29
    assert lists.CATEGORIES[0] == "Supplies"
    assert lists.CATEGORIES[13] == "Meal"
    assert lists.CATEGORIES[27] == "Stationery"
    assert lists.CATEGORIES[28] == "Office equipment"
    assert all(c == c.strip() for c in lists.CATEGORIES)


def test_chargeable_options_equal_the_template_validation_of_l12():
    wb = load_workbook(lists.TEMPLATE_PATH)
    try:
        dvs = [dv for dv in wb["Expenses"].data_validations.dataValidation if "L12" in dv.sqref]
    finally:
        wb.close()
    assert len(dvs) == 1
    assert dvs[0].formula1.strip('"').split(",") == lists.CHARGEABLE_OPTIONS
    assert lists.CHARGEABLE_OPTIONS == ["Yes to client", "Yes to other entity", "No"]


def test_countries_of_booking_are_the_fifteen_in_order():
    assert lists.COUNTRIES_OF_BOOKING == [
        "United States", "Indonesia", "Malaysia", "Singapore", "Vietnam",
        "Thailand", "Philippines", "India", "Japan", "China", "Hong Kong",
        "Australia", "United Kingdom", "France", "Germany",
    ]


def test_office_currency_maps_each_office_to_its_currency():
    assert lists.OFFICE_CURRENCY == {"ID": "IDR", "MY": "MYR", "SG": "SGD"}


@pytest.mark.parametrize("category, description", [
    ("Taxi", "Transport"), ("Transportation fee", "Transport"), ("Travel", "Transport"),
    ("Meal", "Meals"), ("Food", "Meals"), ("Coffee", "Meals"),
    ("Hotel", "Hotel"), ("Software", "Software"),
])
def test_description_groups_transport_and_meals(category, description):
    assert lists.description_for(category) == description
