"""Writes the claim file: a filled copy of the claim template. The template itself is only read."""
from __future__ import annotations

import calendar
import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.drawing.image import Image

import convert
import lists


@dataclass
class Claim:
    employee_name: str
    office: str                       # "SG", "MY" or "ID"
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
            raise ValueError(
                f"'{self.category}' is not one of the template's fixed categories: {lists.CATEGORIES}")
        if self.chargeable not in (None, "") and self.chargeable not in lists.CHARGEABLE_OPTIONS:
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
    def from_first_claim(cls, claim: Claim) -> ClaimHeader:
        """The header of a claim that names none: employee, office, target and month of its first receipt."""
        return cls(claim.employee_name, claim.office, claim.receipt_date.year, claim.receipt_date.month,
                   claim.target_currency)


FIRST_ROW, LAST_ROW = 12, 65
MAX_CLAIMS = LAST_ROW - FIRST_ROW + 1
RECEIPTS_NOTE = "In 'Receipt' tab"
RATE_ROWS = range(2, 10)          # Expenses!H2:I9
RATE_FORMAT = "#,##0.0000"
UNSET_COLUMN_WIDTH = 8.43         # what a spreadsheet program shows for a column the template sets no width for
MAX_COLUMN_WIDTH = 120
FIRST_RECEIPT_ROW = 11            # Receipt!B11 holds the picture of receipt No. 1


def write_claims(template_path, output_path, items: list[tuple[Claim, str | os.PathLike]],
                 header: ClaimHeader | None = None) -> Path:
    """Fills a copy of the template with the claim and puts it at `output_path`.

    The copy is filled under a temporary name in the output folder and moved into place at the
    end, so a failure leaves no partial file and keeps an earlier file of that name.
    """
    if not items:
        raise ValueError("write_claims needs at least one (Claim, receipt_image_path) item")
    if len(items) > MAX_CLAIMS:
        raise ValueError(
            f"{len(items)} claims exceed the template's data range (rows {FIRST_ROW}-{LAST_ROW}, {MAX_CLAIMS} max)")
    header = header or ClaimHeader.from_first_claim(items[0][0])
    claims = [claim for claim, _ in items]
    rates = _rate_table(header, claims)
    output_path = Path(output_path)
    descriptor, temporary = tempfile.mkstemp(dir=output_path.parent, prefix=".claim-", suffix=".xlsx")
    os.close(descriptor)
    try:
        shutil.copyfile(template_path, temporary)
        workbook = load_workbook(temporary)
        _fill_expenses(workbook["Expenses"], header, claims, rates)
        if "Expenses_for_Glints" in workbook.sheetnames:
            _fill_glints(workbook["Expenses_for_Glints"], header, claims)
        _embed_receipts(workbook["Receipt"], [image_path for _, image_path in items])
        workbook.save(temporary)
        os.replace(temporary, output_path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return output_path


def write_claim(template_path, output_path, claim: Claim, receipt_image_path,
                header: ClaimHeader | None = None) -> Path:
    """A claim of one receipt."""
    return write_claims(template_path, output_path, [(claim, receipt_image_path)], header)


def _rate_table(header: ClaimHeader, claims: list[Claim]) -> list[tuple[str, int | float]]:
    """The rows of Expenses!H2:I9: each currency with its units per 1 unit of the target currency.

    The target comes first, then the payout currency, then the receipts' currencies by code.
    """
    target = header.target_currency
    codes = list(dict.fromkeys(
        [target, header.payout_currency, *sorted(convert.code(claim.actual_currency) for claim in claims)]))
    if len(codes) > len(RATE_ROWS):
        raise ValueError(
            f"{len(codes)} currencies need rates, but the template's rate table (H2:I9) holds {len(RATE_ROWS)}.")
    return [(code, 1 if code == target
             else convert.rate_per_target(code, target, header.claim_year, header.claim_month)) for code in codes]


class _Formula(str):
    """A formula the writer itself builds. Any other text is saved as text."""


def _put(cell, value) -> None:
    """Writes a value. Text from a receipt or the header stays text, even when it starts with "="."""
    cell.value = value
    if isinstance(value, str) and not isinstance(value, _Formula):
        cell.data_type = "s"  # openpyxl would save a string that starts with "=" as a live formula


def _fill_header(ws, header: ClaimHeader) -> None:
    """The steps both data sheets share: empty data rows, the header cells and the sign-off block."""
    for row in ws.iter_rows(min_row=FIRST_ROW, max_row=LAST_ROW, max_col=ws.max_column):
        for cell in row:
            cell.value = None
    _put(ws["D2"], header.employee_name)
    _put(ws["D3"], header.payout_currency)
    _put(ws["D4"], calendar.month_name[header.claim_month])
    _put(ws["D5"], header.office)
    _put(ws["D6"], RECEIPTS_NOTE)
    if header.validated_by is not None:
        _put(ws["C68"], header.validated_by or None)
    if header.business_director:
        _put(ws["B75"], header.business_director)
    if header.director:
        _put(ws["D75"], header.director)


def _shared_values(number: int, claim: Claim) -> list:
    """Columns A to F, the same on both data sheets."""
    return [number, claim.receipt_date, claim.description, claim.country_of_booking or None,
            convert.code(claim.actual_currency), claim.amount_actual]


def _write_row(ws, row: int, values: list) -> None:
    for column, value in enumerate(values, start=1):
        _put(ws.cell(row=row, column=column), value)


def _fill_expenses(ws, header: ClaimHeader, claims: list[Claim], rates: list[tuple[str, int | float]]) -> None:
    _fill_header(ws, header)
    ws["H1"] = None
    for row in RATE_ROWS:
        ws[f"H{row}"] = ws[f"I{row}"] = None
    for row, (code, rate) in zip(RATE_ROWS, rates):
        _put(ws[f"H{row}"], code)
        ws[f"I{row}"] = rate
        ws[f"I{row}"].number_format = RATE_FORMAT
    _put(ws["G11"], f"Amount in {header.target_currency}")
    _put(ws["G67"], f"Total {header.target_currency}")
    for row, claim in enumerate(claims, start=FIRST_ROW):
        _write_row(ws, row, [
            *_shared_values(row - FIRST_ROW + 1, claim),
            _Formula(f'=IF(E{row}="","",F{row}/INDEX($I$2:$I$9,MATCH(E{row},$H$2:$H$9,0)))'),
            claim.category, claim.client or None, claim.project or None, claim.project_code or None,
            claim.chargeable or None, claim.chargeable_other_entity or None, claim.remarks or None])
    _widen_columns(ws, "IJKMN")


def _fill_glints(ws, header: ClaimHeader, claims: list[Claim]) -> None:
    """The client variant: the same rows, plus the amount in the payout currency."""
    _fill_header(ws, header)
    payout = header.payout_currency
    _put(ws["G11"], f"Amount in {header.target_currency}")
    _put(ws["H11"], f"Amount in {payout}")
    _put(ws["G67"], f"Total {header.target_currency}")
    _put(ws["H67"], f"Total {payout}")
    quoted_payout = payout.replace('"', '""')  # the code sits inside a string of the formula
    for row, claim in enumerate(claims, start=FIRST_ROW):
        _write_row(ws, row, [
            *_shared_values(row - FIRST_ROW + 1, claim),
            _Formula(f'=IF(E{row}="","",F{row}/INDEX(Expenses!$I$2:$I$9,MATCH(E{row},Expenses!$H$2:$H$9,0)))'),
            _Formula(f'=IF(G{row}="","",G{row}*INDEX(Expenses!$I$2:$I$9,'
                     f'MATCH("{quoted_payout}",Expenses!$H$2:$H$9,0)))'),
            claim.client or None, claim.client or None, claim.project or None, claim.project_code or None,
            claim.chargeable or None, claim.chargeable_other_entity or None, claim.remarks or None])
    _widen_columns(ws, "IJKLNO")


def _widen_columns(ws, letters: str) -> None:
    """Widens each free-text column to its longest value in the data rows plus 2. No column gets narrower."""
    for letter in letters:
        longest = max((len(str(cell.value)) for cell in ws[letter][FIRST_ROW - 1:LAST_ROW] if cell.value is not None),
                      default=0)
        needed = min(longest + 2, MAX_COLUMN_WIDTH)
        # Looked up before indexing: indexing creates the entry, and a new entry reads 13.
        current = ws.column_dimensions[letter].width if letter in ws.column_dimensions else UNSET_COLUMN_WIDTH
        if needed > current:
            ws.column_dimensions[letter].width = needed


def _embed_receipts(ws, image_paths: list) -> None:
    """Each receipt's picture at the top-left corner of the cell beside its number."""
    ws._images = []
    for row, image_path in enumerate(image_paths, start=FIRST_RECEIPT_ROW):
        image = Image(image_path)
        _fit_image_to_cell(image, ws, row, "B")
        ws.add_image(image, f"B{row}")


def _fit_image_to_cell(img, ws, row, column, margin=0.92):
    """Scales the image down to fit inside its cell, keeping the aspect ratio. Never enlarges."""
    row_height_pt = ws.row_dimensions[row].height or 15.0
    col_width_units = ws.column_dimensions[column].width or 8.43
    max_height_px = row_height_pt * (96 / 72) * margin
    max_width_px = (col_width_units * 7 + 5) * margin
    scale = min(max_width_px / img.width, max_height_px / img.height, 1.0)
    img.width = int(img.width * scale)
    img.height = int(img.height * scale)
