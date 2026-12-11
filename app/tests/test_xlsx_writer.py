"""RCP-5 part A: the claim writer fills a copy of the template. Synthetic data only."""
import hashlib
from datetime import date

import openpyxl
import pytest
from PIL import Image

import lists
import xlsx_writer
from xlsx_writer import Claim, ClaimHeader

TEMPLATE = lists.TEMPLATE_PATH


def make_claim(**changes):
    fields = dict(employee_name="Alex Tan", office="ID", receipt_date=date(2026, 9, 30), description="Transport",
                  actual_currency="MYR", amount_actual=55.0, category="Taxi")
    fields.update(changes)
    return Claim(**fields)


def make_image(tmp_path, name="receipt.jpg", size=(960, 1280)):
    path = tmp_path / name
    Image.new("RGB", size, "white").save(path, "JPEG")
    return path


def alex_items(tmp_path):
    image = make_image(tmp_path)
    first = make_claim(client="Client A", project="Project A", project_code="PRJ-0001",
                       chargeable="Yes to client", remarks="KLIA Ekspres: single trip")
    second = make_claim(receipt_date=date(2026, 10, 2), description="Meals", actual_currency="IDR",
                        amount_actual=44000, category="Coffee")
    return [(first, image), (second, image)]


def write_alex(tmp_path, **header_fields):
    header = ClaimHeader("Alex Tan", "ID", 2026, 9, **header_fields)
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "claim.xlsx", alex_items(tmp_path), header)
    return openpyxl.load_workbook(out)


# ---- Claim and ClaimHeader ----------------------------------------------------------------------

def test_unknown_category_raises():
    with pytest.raises(ValueError, match="'Not A Real Category' is not one of the template's fixed categories"):
        make_claim(category="Not A Real Category")


def test_unknown_chargeable_raises():
    with pytest.raises(ValueError, match="'Maybe' is not one of the template's fixed Chargeable\\? values"):
        make_claim(chargeable="Maybe")


@pytest.mark.parametrize("option", lists.CHARGEABLE_OPTIONS)
def test_each_chargeable_option_is_accepted(option):
    assert make_claim(chargeable=option).chargeable == option


@pytest.mark.parametrize("month", [0, 13])
def test_header_month_outside_1_12_raises(month):
    with pytest.raises(ValueError, match=f"claim month must be 1-12, got {month}"):
        ClaimHeader("Alex Tan", "SG", 2026, month)


def test_id_office_defaults_payout_to_idr():
    header = ClaimHeader("Alex Tan", "ID", 2026, 9, target_currency=" sgd ")
    assert (header.target_currency, header.payout_currency) == ("SGD", "IDR")


def test_header_from_first_claim_takes_month_from_receipt_date():
    header = ClaimHeader.from_first_claim(make_claim(office="MY"))
    assert (header.employee_name, header.office, header.claim_year, header.claim_month) == ("Alex Tan", "MY", 2026, 9)
    assert header.payout_currency == "MYR"


# ---- the Expenses and Expenses_for_Glints sheets ------------------------------------------------

def test_header_cells_on_both_sheets(tmp_path):
    wb = write_alex(tmp_path)
    for name in ("Expenses", "Expenses_for_Glints"):
        ws = wb[name]
        assert [ws[f"D{r}"].value for r in range(2, 7)] == ["Alex Tan", "IDR", "September", "ID", "In 'Receipt' tab"]


def test_expenses_row_values_and_g_formula(tmp_path):
    ws = write_alex(tmp_path)["Expenses"]
    assert [ws["A12"].value, ws["A13"].value] == [1, 2]
    assert ws["B12"].value.date() == date(2026, 9, 30)
    assert (ws["C12"].value, ws["E12"].value, ws["F12"].value, ws["H12"].value) == ("Transport", "MYR", 55.0, "Taxi")
    assert (ws["I12"].value, ws["J12"].value, ws["K12"].value) == ("Client A", "Project A", "PRJ-0001")
    assert (ws["L12"].value, ws["N12"].value) == ("Yes to client", "KLIA Ekspres: single trip")
    assert ws["G12"].value == '=IF(E12="","",F12/INDEX($I$2:$I$9,MATCH(E12,$H$2:$H$9,0)))'
    assert ws["G13"].value == '=IF(E13="","",F13/INDEX($I$2:$I$9,MATCH(E13,$H$2:$H$9,0)))'
    assert ws["D12"].value is None


def test_glints_columns_and_formulas(tmp_path):
    wb = write_alex(tmp_path)
    plain, glints = wb["Expenses"], wb["Expenses_for_Glints"]
    for row in (12, 13):
        assert [glints.cell(row, c).value for c in range(1, 7)] == [plain.cell(row, c).value for c in range(1, 7)]
    assert glints["I12"].value == glints["J12"].value == "Client A"
    assert (glints["K12"].value, glints["L12"].value, glints["M12"].value) == ("Project A", "PRJ-0001", "Yes to client")
    assert glints["O12"].value == plain["N12"].value
    assert glints["G12"].value == '=IF(E12="","",F12/INDEX(Expenses!$I$2:$I$9,MATCH(E12,Expenses!$H$2:$H$9,0)))'
    assert glints["H12"].value == '=IF(G12="","",G12*INDEX(Expenses!$I$2:$I$9,MATCH("IDR",Expenses!$H$2:$H$9,0)))'
    assert glints["H13"].value.startswith('=IF(G13="","",G13*INDEX(')
    assert (glints["G11"].value, glints["H11"].value) == ("Amount in SGD", "Amount in IDR")
    assert (glints["G67"].value, glints["H67"].value) == ("Total SGD", "Total IDR")
    assert (plain["G11"].value, plain["G67"].value) == ("Amount in SGD", "Total SGD")


def test_sign_off_names(tmp_path):
    wb = write_alex(tmp_path, validated_by="Sam Lee", business_director="Jo Lim", director="Kim Park")
    for name in ("Expenses", "Expenses_for_Glints"):
        ws = wb[name]
        assert (ws["C68"].value, ws["B75"].value, ws["D75"].value) == ("Sam Lee", "Jo Lim", "Kim Park")


def test_validated_by_none_keeps_template_and_empty_string_clears(tmp_path):
    template_value = openpyxl.load_workbook(TEMPLATE)["Expenses"]["C68"].value
    assert write_alex(tmp_path)["Expenses"]["C68"].value == template_value
    assert write_alex(tmp_path, validated_by="")["Expenses"]["C68"].value is None


def test_rows_14_to_65_empty_and_sheet_names(tmp_path):
    wb = write_alex(tmp_path)
    assert wb.sheetnames == ["Expenses", "Expenses_for_Glints", "Receipt", "Lists"]
    for name in ("Expenses", "Expenses_for_Glints"):
        ws = wb[name]
        assert [c.value for row in ws.iter_rows(min_row=14, max_row=65) for c in row if c.value is not None] == []


def test_template_bytes_unchanged(tmp_path):
    before = hashlib.sha256(TEMPLATE.read_bytes()).hexdigest()
    write_alex(tmp_path)
    assert hashlib.sha256(TEMPLATE.read_bytes()).hexdigest() == before
