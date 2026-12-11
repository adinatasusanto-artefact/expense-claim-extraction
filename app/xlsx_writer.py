"""Writes a claim into a copy of the company's claim template.

The template file is never modified: the writer copies it, then fills the copy. Amounts are
floats because the ticket fixes them; the writer does no money arithmetic (column G and the
totals in row 66 are Excel formulas).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import convert
import lists


@dataclass
class Claim:
    employee_name: str
    office: str
    receipt_date: date
    description: str
    actual_currency: str
    amount_actual: float
    category: str
    target_currency: str = "SGD"
    country_of_booking: str | None = None
    client: str | None = None
    project: str | None = None
    project_code: str | None = None
    chargeable: str | None = None
    chargeable_other_entity: str | None = None
    remarks: str | None = None

    def __post_init__(self) -> None:
        if self.category not in lists.CATEGORIES:
            raise ValueError(f"'{self.category}' is not one of the template's fixed categories: {lists.CATEGORIES}")
        if self.chargeable and self.chargeable not in lists.CHARGEABLE_OPTIONS:
            raise ValueError(
                f"'{self.chargeable}' is not one of the template's fixed Chargeable? values: "
                f"{lists.CHARGEABLE_OPTIONS}")


@dataclass
class ClaimHeader:
    employee_name: str
    office: str
    claim_year: int
    claim_month: int
    target_currency: str = "SGD"
    payout_currency: str | None = None
    validated_by: str | None = None
    business_director: str | None = None
    director: str | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.claim_month <= 12:
            raise ValueError(f"claim month must be 1-12, got {self.claim_month}")
        self.target_currency = convert.code(self.target_currency)
        self.payout_currency = convert.code(
            self.payout_currency or lists.OFFICE_CURRENCY.get(self.office, self.target_currency))

    @classmethod
    def from_first_claim(cls, claim: Claim) -> "ClaimHeader":
        return cls(claim.employee_name, claim.office, claim.receipt_date.year, claim.receipt_date.month,
                   target_currency=claim.target_currency)
