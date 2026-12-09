"""Builds template/expense-claim-template.xlsx: the blank claim form.

The workbook is written cell by cell from this script, so it holds only what
is listed here: no receipts, no people, placeholder client and project names.
Run with `make template`. The app reads the file and never changes it.
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

OUT = Path(__file__).resolve().parent.parent / "template" / "expense-claim-template.xlsx"

FIRST_DATA_ROW, LAST_DATA_ROW = 12, 65
CATEGORIES = [
    "Supplies", "Staff Entertainment", "Travel", "Postage", "Receptions",
    "Marketing", "Training", "Telecom", "Software", "Hotel",
    "Printing & Stationery", "Insurance", "Fixed Assets", "Meal",
    "Transportation fee", "Food", "Taxi", "Travel insurance", "E-sim",
    "Flight", "Laptop", "Laptop delivery", "Phone", "Headset",
    "Laptop insurance", "Gift", "Coffee", "Stationery ", "Office equipment",
]  # 29 values; "Stationery " keeps the trailing space of the form
CLIENTS = [f"Client {chr(ord('A') + i)}" for i in range(6)]
PROJECTS = [f"Project {chr(ord('A') + i)}" for i in range(6)]
CURRENCIES = "USD,IDR,MYR,RM,SGD,VND,THB,EUR,GBP,AUD,JPY,CNY,HKD,KRW,INR,PHP,AED"
COUNTRIES = ("United States,Indonesia,Malaysia,Singapore,Vietnam,Thailand,Philippines,India,Japan,China,"
             "Hong Kong,Australia,United Kingdom,France,Germany")
CHARGEABLE = "Yes to client,Yes to other entity,No"

THIN = Side(style="thin")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
LABEL_FILL = PatternFill("solid", fgColor="FFD8D8D8")
VALUE_FILL = PatternFill("solid", fgColor="FFF2F2F2")
HEAD_FILL = PatternFill("solid", fgColor="FFEFEFEF")
R10 = Font(name="Roboto", size=10, color="FF000000")
R10B = Font(name="Roboto", size=10, bold=True, color="FF000000")
R12 = Font(name="Roboto", size=12, color="FF000000")
R12_RED = Font(name="Roboto", size=12, bold=True, color="FFFF0000")

EXPENSES_HEAD = [
    "No.", "Date", "Claim Description", "Country of booking", "Actual Currency",
    "Amount in Actual Currency", "Amount in SGD", "Category", "Client", "Project",
    "Project code @ Unique Project ID\n(Please enter the same code used in the project system)",
    "Chargeable?", "If chargeable to other entity: specify which one", "Remarks",
]
# The client variant repeats Client in I and J and adds the reimbursement amount in H.
GLINTS_HEAD = EXPENSES_HEAD[:7] + ["Amount in IDR", "Client"] + EXPENSES_HEAD[8:]
EXPENSES_WIDTHS = {"A": 6.2, "B": 10.4, "C": 28.9, "D": 18.1, "E": 15.4, "F": 14.8, "G": 14.6, "H": 22.1,
                   "I": 12.7, "K": 31.1, "L": 17.6, "M": 21.8, "N": 31.2, "O": 6.4}
GLINTS_WIDTHS = {"A": 6.2, "B": 10.4, "C": 28.9, "D": 18.1, "E": 15.4, "F": 14.8, "G": 14.6, "H": 31.3,
                 "I": 12.7, "L": 31.1, "M": 17.6, "N": 21.8, "O": 31.2, "P": 6.4}


def col(index: int) -> str:
    return chr(ord("A") + index)


def list_validation(ws, formula: str, cells: str) -> None:
    dv = DataValidation(type="list", formula1=formula, allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(cells)


def claim_sheet(ws, head: list[str], widths: dict, glints: bool) -> None:
    ws.sheet_view.showGridLines = False
    for letter, width in widths.items():
        ws.column_dimensions[letter].width = width
    ws.row_dimensions[1].height = 111.0 if glints else 40.5
    for row in range(2, 11):
        ws.row_dimensions[row].height = 18.0
    ws.row_dimensions[11].height = 35.25

    labels = ["Employee name:", "Currency of the claims: ", "Month: ", "Office:", "Receipts:"]
    for row, label in enumerate(labels, start=2):
        ws[f"C{row}"] = label
        ws[f"C{row}"].font, ws[f"C{row}"].fill = R12, LABEL_FILL
        ws[f"D{row}"].font, ws[f"D{row}"].fill = R12, VALUE_FILL
    if not glints:  # rate table H2:I9, filled by the app
        for row in range(2, 10):
            ws[f"H{row}"].font = R12
            ws[f"I{row}"].font = R12
            ws[f"H{row}"].alignment = Alignment(vertical="bottom")
            ws[f"I{row}"].alignment = Alignment(horizontal="right", vertical="bottom")

    money_cols = {"F", "G", "H"} if glints else {"F", "G"}
    for i, text in enumerate(head):
        c = ws[f"{col(i)}11"]
        c.value, c.font, c.fill, c.border = text, R10B, HEAD_FILL, BOX
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in range(FIRST_DATA_ROW, LAST_DATA_ROW + 1):
        ws.row_dimensions[row].height = 15.75
        for i in range(len(head)):
            c = ws[f"{col(i)}{row}"]
            c.font, c.border = R10, BOX
            if col(i) == "A":
                c.number_format = "0"
            elif col(i) == "B":
                c.number_format = "dd/MM/yyyy"
            elif col(i) in money_cols:
                c.number_format = "#,##0.00"

    ws["F66"], ws["G66"] = "mixed currencies", "=SUM(G2:G65)"
    ws["F67"], ws["G67"] = "Total", "Total SGD"
    total_cols = "FGH" if glints else "FG"
    if glints:
        ws["H66"], ws["H67"] = "=SUM(H12:H65)", "Total SGD"
    for letter in total_cols:
        ws[f"{letter}66"].font, ws[f"{letter}66"].border = R12_RED, BOX
        ws[f"{letter}66"].number_format = "#,##0.00"
        ws[f"{letter}67"].font = R12
        ws[f"{letter}67"].number_format = "#,##0.00"

    ws["B68"], ws["D68"] = "Validate by:", "Approved by:"
    ws["B74"] = ws["D74"] = "_____________________________"
    ws["B75"] = "Business Director or Leader Name"
    ws["B76"], ws["D76"] = "Business Director", " Director"
    for cell in ("B68", "D68", "B74", "D74", "B76", "D76"):
        ws[cell].font = R12
    ws["B75"].font = Font(name="Calibri", size=12, bold=True, color="FFFF0000")

    rows = f"{FIRST_DATA_ROW}:{{c}}{LAST_DATA_ROW}"
    list_validation(ws, '"SG,MY,ID"', "D5")
    list_validation(ws, '"In folder,In \'Receipt\' tab"', "D6")
    list_validation(ws, f'"{COUNTRIES}"', f"D{rows.format(c='D')}")
    list_validation(ws, f'"{CURRENCIES}"', f"E{rows.format(c='E')}")
    if glints:
        list_validation(ws, "Lists!$D$2:$D$1000", f"I{rows.format(c='J')}")
        list_validation(ws, "Lists!$E$2:$E$20", f"K{rows.format(c='K')}")
        list_validation(ws, f'"{CHARGEABLE}"', f"M{rows.format(c='M')}")
        ws.freeze_panes = "A12"
    else:
        list_validation(ws, "Lists!$B$2:$B$1000", f"H{rows.format(c='H')}")
        list_validation(ws, "Lists!$D$2:$D$1000", f"I{rows.format(c='I')}")
        list_validation(ws, "Lists!$E$2:$E$20", f"J{rows.format(c='J')}")
        list_validation(ws, f'"{CHARGEABLE}"', f"L{rows.format(c='L')}")


def receipt_sheet(ws) -> None:
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 6.8
    ws.column_dimensions["B"].width = 114.67
    ws.column_dimensions["C"].width = 6.8
    ws["B3"] = "IMPORTANT!"
    ws["B4"] = "For receipts, you may either:"
    ws["B5"] = ("1. Compile all your receipts into one folder and number each receipt according to your "
                "expense number in 'Expenses' tab. Please send the folder together with this form.")
    ws["B6"] = "OR"
    ws["B7"] = ("2. Arrange all your receipts (screenshots or pictures) in this tab, and number them "
                "according to your expense number in 'Expenses' tab.")
    ws["A9"] = "If option 2 is chosen, drop your receipts here (please amend the row sizes accordingly):"
    ws["A10"], ws["B10"] = "No.", "Receipts"
    for cell in ("A10", "B10"):
        ws[cell].border = BOX
    for number in range(1, 55):  # receipt No. 1 sits at A11, No. 54 at A64
        row = 10 + number
        ws[f"A{row}"] = number
        ws[f"A{row}"].border = ws[f"B{row}"].border = BOX
        ws.row_dimensions[row].height = 408.75


def lists_sheet(ws) -> None:
    ws.column_dimensions["B"].width = 26.2
    ws.column_dimensions["D"].width = 36.8
    ws.column_dimensions["E"].width = 45.8
    ws["B1"], ws["D1"], ws["E1"] = "Category ", "Client", "Project"
    for i, value in enumerate(CATEGORIES, start=2):
        ws[f"B{i}"] = value
    for i, value in enumerate(CLIENTS, start=2):
        ws[f"D{i}"] = value
    for i, value in enumerate(PROJECTS, start=2):
        ws[f"E{i}"] = value


def build() -> Path:
    wb = Workbook()
    expenses = wb.active
    expenses.title = "Expenses"
    claim_sheet(expenses, EXPENSES_HEAD, EXPENSES_WIDTHS, glints=False)
    claim_sheet(wb.create_sheet("Expenses_for_Glints"), GLINTS_HEAD, GLINTS_WIDTHS, glints=True)
    receipt_sheet(wb.create_sheet("Receipt"))
    lists_sheet(wb.create_sheet("Lists"))
    wb.properties.creator = "expense-claim-extraction"
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
