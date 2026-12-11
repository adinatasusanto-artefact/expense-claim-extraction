"""The claim template's dropdown lists: one source for the page, the parser and the writer."""
from __future__ import annotations

from pathlib import Path

TEMPLATE_PATH = Path(__file__).parent.parent / "template" / "expense-claim-template.xlsx"

# Lists!B2:B30 of the template. Cell B29 reads "Stationery " there; the trailing space is dropped.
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

_TRANSPORT = {"Taxi", "Transportation fee", "Travel"}
_MEALS = {"Meal", "Food", "Coffee"}


def description_for(category: str) -> str:
    """The claim description (column C) that belongs to a category (column H)."""
    if category in _TRANSPORT:
        return "Transport"
    if category in _MEALS:
        return "Meals"
    return category
