"""Draws the synthetic receipts in samples/. Every vendor, address and number is made up.

Run with `make samples`.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "samples"

RECEIPTS = {
    "receipt-01-cafe-myr.png": [
        ("c", "KOPI SATU CAFE"), ("c", "12 Jalan Contoh, 50000 Kuala Lumpur"), ("c", "Malaysia"), ("-", ""),
        ("l", "Date: 03/10/2026   Time: 08:42"), ("l", "Table 4   Cashier: 02"), ("-", ""),
        ("r", ("1 x Flat White", "12.00")), ("r", ("1 x Butter Croissant", "8.50")), ("-", ""),
        ("r", ("Subtotal", "20.50")), ("r", ("Service 10%", "2.05")), ("r", ("SST 6%", "1.23")),
        ("R", ("TOTAL  MYR", "23.78")), ("-", ""), ("c", "Thank you, see you again"),
    ],
    "receipt-02-taxi-idr.png": [
        ("c", "TAKSI BIRU NUSANTARA"), ("c", "Jakarta, Indonesia"), ("-", ""),
        ("l", "Tanggal: 07-10-2026  19:15"), ("l", "No. Taksi: TB 4471"), ("l", "Dari: Bandara Soekarno-Hatta T3"),
        ("l", "Ke: Jl. Contoh Raya, Jakarta Selatan"), ("-", ""),
        ("r", ("Argo", "Rp 182.000")), ("r", ("Tol", "Rp 23.500")), ("r", ("Parkir", "Rp 9.500")),
        ("R", ("TOTAL", "Rp 215.000")), ("-", ""), ("c", "Terima kasih"),
    ],
    "receipt-03-software-usd.png": [
        ("c", "CLOUDWIDGET INC."), ("c", "500 Example Street, San Francisco, CA, United States"), ("-", ""),
        ("l", "Invoice date: October 12, 2026"), ("l", "Bill to: Alex Tan"), ("-", ""),
        ("r", ("Team plan, 1 seat, Oct 2026", "$24.00")), ("r", ("Extra build minutes (1,000)", "$10.00")),
        ("-", ""), ("r", ("Subtotal", "$34.00")), ("r", ("Tax", "$0.00")),
        ("R", ("Amount paid  USD", "$34.00")), ("-", ""), ("c", "Paid. Thank you."),
    ],
    "receipt-04-hotel-sgd.png": [
        ("c", "HARBOUR VIEW HOTEL"), ("c", "8 Sample Quay, Singapore 049000"), ("-", ""),
        ("l", "Guest: Alex Tan"), ("l", "Check-in: 14 Oct 2026"), ("l", "Check-out: 16 Oct 2026"),
        ("l", "Invoice date: 16 Oct 2026"), ("-", ""),
        ("r", ("Deluxe room, 2 nights", "420.00")), ("r", ("Service charge 10%", "42.00")),
        ("r", ("GST 9%", "41.58")), ("R", ("TOTAL  SGD", "503.58")), ("-", ""), ("c", "We hope you enjoyed your stay"),
    ],
}


def font(size: int, bold: bool = False):
    names = (["Courier New Bold.ttf", "DejaVuSansMono-Bold.ttf"] if bold else ["Courier New.ttf", "DejaVuSansMono.ttf"])
    for name in names + ["Menlo.ttc"]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def draw(lines) -> Image.Image:
    width, pad, step = 640, 36, 34
    image = Image.new("RGB", (width, pad * 2 + step * len(lines)), "#fbfaf6")
    pen = ImageDraw.Draw(image)
    normal, strong = font(22), font(26, bold=True)
    y = pad
    for kind, value in lines:
        if kind == "-":
            pen.line([(pad, y + step // 2), (width - pad, y + step // 2)], fill="#888", width=1)
        elif kind == "c":
            used = strong if y == pad else normal
            pen.text(((width - pen.textlength(value, font=used)) / 2, y), value, fill="#111", font=used)
        elif kind == "l":
            pen.text((pad, y), value, fill="#111", font=normal)
        else:
            used = strong if kind == "R" else normal
            left, right = value
            pen.text((pad, y), left, fill="#111", font=used)
            pen.text((width - pad - pen.textlength(right, font=used), y), right, fill="#111", font=used)
        y += step
    return image


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, lines in RECEIPTS.items():
        draw(lines).save(OUT / name)
        print(OUT / name)
    # one JPEG, for the tests that need a non-PNG image
    draw(RECEIPTS["receipt-02-taxi-idr.png"]).save(OUT / "receipt-05-taxi-idr.jpg", quality=90)
    print(OUT / "receipt-05-taxi-idr.jpg")
