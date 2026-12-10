"""The claim template's dropdown lists: the one source for every value the form accepts.

The fixed lists mirror the template. Clients, projects and the Validated by name are
read from the template file, which is never written.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "template" / "expense-claim-template.xlsx"

# Lists!B2:B30. The template's B29 carries a trailing space; the constant does not.
CATEGORIES = [
    "Supplies", "Staff Entertainment", "Travel", "Postage", "Receptions",
    "Marketing", "Training", "Telecom", "Software", "Hotel",
    "Printing & Stationery", "Insurance", "Fixed Assets", "Meal",
    "Transportation fee", "Food", "Taxi", "Travel insurance", "E-sim",
    "Flight", "Laptop", "Laptop delivery", "Phone", "Headset",
    "Laptop insurance", "Gift", "Coffee", "Stationery", "Office equipment",
]

# The data validation of Expenses!D12:D65.
COUNTRIES_OF_BOOKING = [
    "United States", "Indonesia", "Malaysia", "Singapore", "Vietnam",
    "Thailand", "Philippines", "India", "Japan", "China", "Hong Kong",
    "Australia", "United Kingdom", "France", "Germany",
]

# The data validation of Expenses!L12:L65.
CHARGEABLE_OPTIONS = ["Yes to client", "Yes to other entity", "No"]

OFFICE_CURRENCY = {"ID": "IDR", "MY": "MYR", "SG": "SGD"}

_DESCRIPTIONS = {
    "Taxi": "Transport", "Transportation fee": "Transport", "Travel": "Transport",
    "Meal": "Meals", "Food": "Meals", "Coffee": "Meals",
}


def description_for(category: str) -> str:
    """The coarse expense type of claim column C for a category of column H."""
    return _DESCRIPTIONS.get(category, category)


@dataclass(frozen=True)
class TemplateLists:
    clients: tuple[str, ...]
    projects: tuple[str, ...]
    validated_by: str


@functools.cache
def template_lists() -> TemplateLists:
    """Read once per process; a changed template shows after a restart."""
    workbook = load_workbook(TEMPLATE_PATH, read_only=True, data_only=True)
    try:
        rows = list(workbook["Lists"].iter_rows(min_row=2, min_col=4, max_col=5, values_only=True))
        validated_by = workbook["Expenses"]["C68"].value
    finally:
        workbook.close()
    return TemplateLists(
        clients=_unique(row[0] for row in rows),
        projects=_unique(row[1] for row in rows),
        validated_by=_clean(validated_by),
    )


def _clean(value) -> str:
    return "" if value is None else str(value).strip()


def _unique(values) -> tuple[str, ...]:
    return tuple(dict.fromkeys(text for text in map(_clean, values) if text))
