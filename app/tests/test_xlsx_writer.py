"""The claim writer: a copy of the template with the header, the rate table and one row per receipt."""
from datetime import date, datetime

import pytest
from openpyxl import load_workbook
from PIL import Image as PILImage

import bi_rates
import convert
import lists
import xlsx_writer
from xlsx_writer import Claim, ClaimHeader

TEMPLATE = lists.TEMPLATE_PATH
HEADER = ClaimHeader("Alex Tan", "ID", 2026, 9)
DATA_SHEETS = ("Expenses", "Expenses_for_Glints")


def claim(**fields):
    base = dict(employee_name="Alex Tan", office="ID", receipt_date=date(2026, 9, 30), description="Transport",
                actual_currency="MYR", amount_actual=55.0, category="Taxi")
    return Claim(**{**base, **fields})


def test_claim_refuses_a_category_outside_the_template_list():
    with pytest.raises(ValueError) as error:
        claim(category="Not A Real Category")
    assert str(error.value) == f"'Not A Real Category' is not one of the template's fixed categories: {lists.CATEGORIES}"


def test_claim_refuses_a_chargeable_value_outside_the_template_list():
    with pytest.raises(ValueError) as error:
        claim(chargeable="Maybe")
    assert str(error.value) == f"'Maybe' is not one of the template's fixed Chargeable? values: {lists.CHARGEABLE_OPTIONS}"


@pytest.mark.parametrize("chargeable", [*lists.CHARGEABLE_OPTIONS, None, ""])
def test_claim_accepts_each_chargeable_option_and_no_value(chargeable):
    assert claim(chargeable=chargeable).chargeable == chargeable


@pytest.mark.parametrize("month", [0, 13])
def test_claim_header_refuses_a_month_outside_1_to_12(month):
    with pytest.raises(ValueError) as error:
        ClaimHeader("Alex Tan", "ID", 2026, month)
    assert str(error.value) == f"claim month must be 1-12, got {month}"


def test_claim_header_normalizes_currencies_and_defaults_payout_to_the_office_currency():
    assert ClaimHeader("Alex Tan", "ID", 2026, 9).payout_currency == "IDR"
    assert ClaimHeader("Alex Tan", "ID", 2026, 9, target_currency=" sgd ").target_currency == "SGD"
    assert ClaimHeader("Alex Tan", "ID", 2026, 9, payout_currency="rm").payout_currency == "MYR"
    assert ClaimHeader("Alex Tan", "XX", 2026, 9).payout_currency == "SGD"


def test_header_from_first_claim_takes_employee_office_target_and_month():
    header = ClaimHeader.from_first_claim(claim())
    assert (header.employee_name, header.office, header.claim_year, header.claim_month, header.target_currency,
            header.payout_currency) == ("Alex Tan", "ID", 2026, 9, "SGD", "IDR")


@pytest.fixture
def jpeg(tmp_path):
    path = tmp_path / "receipt.jpg"
    PILImage.new("RGB", (40, 60), "white").save(path, "JPEG")
    return path


def alex_items(jpeg):
    transport = claim(client="Client A", project="Project A", project_code="PRJ-0001",
                      chargeable="Yes to client", remarks="KLIA Ekspres: single trip")
    meals = claim(receipt_date=date(2026, 10, 2), description="Meals", actual_currency="IDR",
                  amount_actual=44000, category="Coffee")
    return [(transport, jpeg), (meals, jpeg)]


def sgd_claim(**fields):
    return claim(office="SG", actual_currency="SGD", amount_actual=1.0, category="Coffee", **fields)


def changed_template(tmp_path, change):
    """A copy of the template after `change(workbook)`, as a used or older template."""
    workbook = load_workbook(TEMPLATE)
    change(workbook)
    path = tmp_path / "template.xlsx"
    workbook.save(path)
    return path


def test_header_cells_and_first_rows_on_both_sheets(tmp_path, jpeg):
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", alex_items(jpeg), HEADER)
    assert out == tmp_path / "out.xlsx"
    wb = load_workbook(out)
    for name in DATA_SHEETS:
        assert [wb[name][f"D{r}"].value for r in range(2, 7)] == [
            "Alex Tan", "IDR", "September", "ID", "In 'Receipt' tab"]
    ws = wb["Expenses"]
    assert [ws["A12"].value, ws["A13"].value] == [1, 2]
    assert ws["B12"].value == datetime(2026, 9, 30)
    assert [ws[f"{c}12"].value for c in "CEFHIJKLN"] == [
        "Transport", "MYR", 55.0, "Taxi", "Client A", "Project A", "PRJ-0001", "Yes to client",
        "KLIA Ekspres: single trip"]
    assert ws["G12"].value == '=IF(E12="","",F12/INDEX($I$2:$I$9,MATCH(E12,$H$2:$H$9,0)))'
    assert ws["G13"].value == '=IF(E13="","",F13/INDEX($I$2:$I$9,MATCH(E13,$H$2:$H$9,0)))'


def test_sign_off_names_on_both_sheets(tmp_path, jpeg):
    def sign_off(template, **names):
        header = ClaimHeader("Alex Tan", "SG", 2026, 9, **names)
        wb = load_workbook(xlsx_writer.write_claims(template, tmp_path / "out.xlsx", [(sgd_claim(), jpeg)], header))
        return [[wb[name][cell].value for cell in ("C68", "B75", "D75")] for name in DATA_SHEETS]

    assert sign_off(TEMPLATE, validated_by="Sam Lee", business_director="Jo Lim", director="Kim Park") == [
        ["Sam Lee", "Jo Lim", "Kim Park"]] * 2

    def pat_validates(workbook):
        for name in DATA_SHEETS:
            workbook[name]["C68"] = "Pat Doe"

    used = changed_template(tmp_path, pat_validates)
    kept = ["Pat Doe", "Business Director or Leader Name", None]
    assert sign_off(used) == [kept] * 2
    assert sign_off(used, validated_by="", business_director="", director="") == [[None, *kept[1:]]] * 2


def test_rows_14_to_65_stay_empty_and_the_template_is_unchanged(tmp_path, jpeg):
    before = TEMPLATE.read_bytes()
    wb = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", alex_items(jpeg), HEADER))
    for name in DATA_SHEETS:
        assert [cell.coordinate for row in wb[name].iter_rows(min_row=14, max_row=65) for cell in row
                if cell.value is not None] == []
    assert wb.sheetnames == ["Expenses", "Expenses_for_Glints", "Receipt", "Lists"]
    assert TEMPLATE.read_bytes() == before


def test_rows_of_a_used_template_are_cleared(tmp_path, jpeg):
    def old_rows(workbook):
        workbook["Expenses"]["C30"] = "old row"
        workbook["Expenses_for_Glints"]["O40"] = "old"

    used = changed_template(tmp_path, old_rows)
    wb = load_workbook(xlsx_writer.write_claims(used, tmp_path / "out.xlsx", [(sgd_claim(), jpeg)]))
    assert (wb["Expenses"]["C30"].value, wb["Expenses_for_Glints"]["O40"].value) == (None, None)


def test_write_claims_refuses_no_items_and_more_than_54(tmp_path, jpeg):
    out = tmp_path / "out.xlsx"
    with pytest.raises(ValueError) as error:
        xlsx_writer.write_claims(TEMPLATE, out, [])
    assert str(error.value) == "write_claims needs at least one (Claim, receipt_image_path) item"
    with pytest.raises(ValueError) as error:
        xlsx_writer.write_claims(TEMPLATE, out, [(sgd_claim(), jpeg)] * 55)
    assert str(error.value) == "55 claims exceed the template's data range (rows 12-65, 54 max)"
    assert not out.exists()


def test_a_failed_write_leaves_no_temp_file_and_keeps_the_earlier_file(tmp_path, jpeg, monkeypatch):
    out = tmp_path / "out.xlsx"
    out.write_bytes(b"earlier claim")

    def failing_load(path):
        raise RuntimeError("stubbed load failure")

    monkeypatch.setattr(xlsx_writer, "load_workbook", failing_load)
    with pytest.raises(RuntimeError, match="stubbed load failure"):
        xlsx_writer.write_claims(TEMPLATE, out, [(sgd_claim(), jpeg)])
    assert out.read_bytes() == b"earlier claim"
    assert list(tmp_path.glob(".claim-*")) == []


def test_write_claim_writes_one_row(tmp_path, jpeg):
    out = xlsx_writer.write_claim(TEMPLATE, tmp_path / "out.xlsx", claim(), jpeg)
    ws = load_workbook(out)["Expenses"]
    assert (ws["A12"].value, ws["C12"].value, ws["A13"].value) == (1, "Transport", None)


def no_lookup(*args, **kwargs):
    raise AssertionError("a rate was looked up")


def test_rate_table_from_the_committed_cache(tmp_path, jpeg, monkeypatch):
    seen, original = [], convert.rate_per_target

    def recording(currency, target, year, month):
        seen.append((year, month))
        return original(currency, target, year, month)

    monkeypatch.setattr(convert, "rate_per_target", recording)
    ws = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", alex_items(jpeg), HEADER))["Expenses"]
    # openpyxl saves a number with 16 significant digits, so the reloaded MYR rate is compared within 1e-12.
    assert [(ws[f"H{r}"].value, ws[f"I{r}"].value) for r in (2, 3, 4)] == [
        ("SGD", 1), ("IDR", 14143.4), ("MYR", pytest.approx(14143.4 / 4436.59, rel=1e-12))]
    assert type(ws["I2"].value) is int
    assert round(ws["I4"].value, 9) == 3.187898814
    assert all(ws[f"I{r}"].number_format == "#,##0.0000" for r in (2, 3, 4))
    assert ws["H1"].value is None
    assert all(ws[f"{c}{r}"].value is None for c in "HI" for r in range(5, 10))
    assert (ws["G11"].value, ws["G67"].value) == ("Amount in SGD", "Total SGD")
    assert seen and set(seen) == {(2026, 9)}


def test_sgd_only_claim_for_sg_writes_rate_1_and_looks_nothing_up(tmp_path, jpeg, monkeypatch):
    monkeypatch.setattr(convert, "rate_per_target", no_lookup)
    monkeypatch.setattr(bi_rates, "monthly_sell_rate", no_lookup)
    ws = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(sgd_claim(), jpeg)]))["Expenses"]
    assert (ws["H2"].value, ws["I2"].value, ws["H3"].value) == ("SGD", 1, None)
    assert type(ws["I2"].value) is int


def test_rate_table_orders_target_payout_then_receipt_currencies(tmp_path, jpeg, monkeypatch):
    monkeypatch.setattr(convert, "rate_per_target", lambda currency, target, year, month: 2.0)
    items = [(claim(office="MY", actual_currency=currency), jpeg) for currency in ("USD", "rm", "IDR")]
    ws = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", items))["Expenses"]
    assert [ws[f"H{r}"].value for r in range(2, 7)] == ["SGD", "MYR", "IDR", "USD", None]
    assert [ws[f"I{r}"].value for r in range(2, 7)] == [1, 2.0, 2.0, 2.0, None]


def test_more_than_8_currencies_are_refused_before_any_lookup(tmp_path, jpeg, monkeypatch):
    monkeypatch.setattr(convert, "rate_per_target", no_lookup)
    items = [(claim(actual_currency=currency), jpeg) for currency in ("USD", "MYR", "EUR", "GBP", "AUD", "JPY", "CNY")]
    with pytest.raises(ValueError) as error:
        xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", items, HEADER)
    assert str(error.value) == "9 currencies need rates, but the template's rate table (H2:I9) holds 8."
    assert list(tmp_path.glob("*.xlsx")) == []


def test_a_currency_without_a_rate_fails_before_any_file_is_written(tmp_path, jpeg):
    with pytest.raises(bi_rates.UnsupportedCurrency):
        xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(claim(actual_currency="INR"), jpeg)], HEADER)
    assert list(tmp_path.glob("*.xlsx")) == [] and list(tmp_path.glob(".claim-*")) == []


def test_glints_rows_match_expenses_and_add_the_payout_amount(tmp_path, jpeg):
    wb = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", alex_items(jpeg), HEADER))
    ex, gl = wb["Expenses"], wb["Expenses_for_Glints"]
    for row in (12, 13):
        assert [gl[f"{c}{row}"].value for c in "ABCDEF"] == [ex[f"{c}{row}"].value for c in "ABCDEF"]
    assert gl["I12"].value == gl["J12"].value == "Client A"
    assert (gl["K12"].value, gl["L12"].value, gl["M12"].value) == ("Project A", "PRJ-0001", "Yes to client")
    assert gl["O12"].value == ex["N12"].value
    assert gl["G12"].value == '=IF(E12="","",F12/INDEX(Expenses!$I$2:$I$9,MATCH(E12,Expenses!$H$2:$H$9,0)))'
    assert gl["H12"].value == '=IF(G12="","",G12*INDEX(Expenses!$I$2:$I$9,MATCH("IDR",Expenses!$H$2:$H$9,0)))'
    assert gl["H13"].value == '=IF(G13="","",G13*INDEX(Expenses!$I$2:$I$9,MATCH("IDR",Expenses!$H$2:$H$9,0)))'
    assert [gl[c].value for c in ("G11", "H11", "G67", "H67")] == [
        "Amount in SGD", "Amount in IDR", "Total SGD", "Total IDR"]


def test_other_entity_lands_in_expenses_m_and_glints_n(tmp_path, jpeg):
    item = sgd_claim(chargeable="Yes to other entity", chargeable_other_entity="Entity B")
    wb = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(item, jpeg)]))
    assert wb["Expenses"]["M12"].value == wb["Expenses_for_Glints"]["N12"].value == "Entity B"


def test_a_template_without_the_glints_sheet_fills_expenses_only(tmp_path, jpeg):
    def no_glints(workbook):
        del workbook["Expenses_for_Glints"]

    wb = load_workbook(xlsx_writer.write_claims(changed_template(tmp_path, no_glints), tmp_path / "out.xlsx",
                                                [(sgd_claim(), jpeg)]))
    assert wb["Expenses"]["C12"].value == "Transport"
    assert wb.sheetnames == ["Expenses", "Receipt", "Lists"]


def test_long_values_widen_their_columns_and_short_ones_keep_the_template_width(tmp_path, jpeg):
    item = claim(client="Client A", project="Project A", project_code="PRJ-0001", remarks="R" * 82)
    wb = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(item, jpeg)], HEADER))
    ex, gl = wb["Expenses"].column_dimensions, wb["Expenses_for_Glints"].column_dimensions
    assert ex["N"].width == 84 and gl["O"].width == 84
    assert (ex["I"].width, ex["K"].width) == (12.7, 31.1)     # template widths above longest + 2
    assert (ex["J"].width, gl["J"].width, gl["K"].width) == (11, 10, 11)  # no template width: 8.43


def test_a_column_never_grows_past_120(tmp_path, jpeg):
    wb = load_workbook(xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(claim(remarks="R" * 130), jpeg)],
                                                HEADER))
    assert wb["Expenses"].column_dimensions["N"].width == 120
    assert wb["Expenses_for_Glints"].column_dimensions["O"].width == 120


# Gate round 1, [security] app/xlsx_writer.py:157: text from a receipt or the header must never become a formula.
FORMULA_TEXT = '=HYPERLINK("http://example.invalid","open")'


def cells_of(path, sheet, *cells):
    ws = load_workbook(path)[sheet]
    return [(ws[cell].data_type, ws[cell].value) for cell in cells]


def test_a_description_that_starts_with_an_equals_sign_is_saved_as_text(tmp_path, jpeg):
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(sgd_claim(description="=1+1"), jpeg)])
    for sheet in DATA_SHEETS:
        assert cells_of(out, sheet, "C12") == [("s", "=1+1")]


@pytest.mark.parametrize(("field", "expenses_cell", "glints_cells"), [
    ("country_of_booking", "D12", ["D12"]),
    ("client", "I12", ["I12", "J12"]),
    ("project", "J12", ["K12"]),
    ("project_code", "K12", ["L12"]),
    ("chargeable_other_entity", "M12", ["N12"]),
    ("remarks", "N12", ["O12"]),
])
def test_receipt_text_that_looks_like_a_formula_is_saved_as_text(tmp_path, jpeg, field, expenses_cell, glints_cells):
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(sgd_claim(**{field: FORMULA_TEXT}), jpeg)])
    assert cells_of(out, "Expenses", expenses_cell) == [("s", FORMULA_TEXT)]
    assert cells_of(out, "Expenses_for_Glints", *glints_cells) == [("s", FORMULA_TEXT)] * len(glints_cells)


@pytest.mark.parametrize(("field", "cell"), [
    ("employee_name", "D2"), ("office", "D5"), ("validated_by", "C68"), ("business_director", "B75"),
    ("director", "D75"),
])
def test_header_text_that_looks_like_a_formula_is_saved_as_text(tmp_path, jpeg, field, cell):
    header = ClaimHeader(**{"employee_name": "Alex Tan", "office": "SG", "claim_year": 2026, "claim_month": 9,
                            "payout_currency": "SGD", field: FORMULA_TEXT})
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(sgd_claim(), jpeg)], header)
    for sheet in DATA_SHEETS:
        assert cells_of(out, sheet, cell) == [("s", FORMULA_TEXT)]


def test_a_currency_that_looks_like_a_formula_is_saved_as_text(tmp_path, jpeg, monkeypatch):
    monkeypatch.setattr(convert, "rate_per_target", no_lookup)   # target, payout and receipt share the one code
    header = ClaimHeader("Alex Tan", "SG", 2026, 9, target_currency="=1+1", payout_currency="=1+1")
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(claim(office="SG", actual_currency="=1+1"), jpeg)],
                                   header)
    assert cells_of(out, "Expenses", "D3", "E12", "H2") == [("s", "=1+1")] * 3
    assert cells_of(out, "Expenses_for_Glints", "D3", "E12") == [("s", "=1+1")] * 2


def test_a_quote_in_the_payout_currency_stays_inside_the_formula_text(tmp_path, jpeg, monkeypatch):
    monkeypatch.setattr(convert, "rate_per_target", no_lookup)
    code = 'S",A1)&("'
    header = ClaimHeader("Alex Tan", "SG", 2026, 9, target_currency=code, payout_currency=code)
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(claim(office="SG", actual_currency=code), jpeg)],
                                   header)
    assert load_workbook(out)["Expenses_for_Glints"]["H12"].value == (
        '=IF(G12="","",G12*INDEX(Expenses!$I$2:$I$9,MATCH("S"",A1)&(""",Expenses!$H$2:$H$9,0)))')


def test_the_writers_and_the_templates_formulas_stay_formulas(tmp_path, jpeg):
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(sgd_claim(description="=1+1"), jpeg)])
    assert [kind for kind, _ in cells_of(out, "Expenses", "G12", "G66")] == ["f", "f"]
    assert [kind for kind, _ in cells_of(out, "Expenses_for_Glints", "G12", "H12", "G66", "H66")] == ["f"] * 4


def test_a_long_remark_that_looks_like_a_formula_still_widens_its_column(tmp_path, jpeg):
    remark = "=" + "R" * 81
    out = xlsx_writer.write_claims(TEMPLATE, tmp_path / "out.xlsx", [(sgd_claim(remarks=remark), jpeg)])
    wb = load_workbook(out)
    assert wb["Expenses"].column_dimensions["N"].width == 84
    assert wb["Expenses_for_Glints"].column_dimensions["O"].width == 84
