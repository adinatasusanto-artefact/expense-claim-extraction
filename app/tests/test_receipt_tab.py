"""The Receipt sheet of the claim file: each receipt's picture beside its number, fitted to its cell."""
from datetime import date

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image
from PIL import Image as PILImage
from PIL import UnidentifiedImageError

import lists
import xlsx_writer
from xlsx_writer import Claim

EMU_PER_PIXEL = 9525


def photo(path, size=(960, 1280)):
    PILImage.new("RGB", size, "white").save(path, "JPEG")
    return path


def sgd_items(tmp_path, count, size=(960, 1280)):
    return [(Claim("Alex Tan", "SG", date(2026, 9, 1), f"Item {i}", "SGD", 1.0, "Coffee"),
             photo(tmp_path / f"r{i}.jpg", size)) for i in range(count)]


def anchors(path):
    return sorted((image.anchor for image in load_workbook(path)["Receipt"]._images), key=lambda a: a._from.row)


def test_three_images_anchor_at_b11_to_b13_and_fit_their_cell(tmp_path):
    out = xlsx_writer.write_claims(lists.TEMPLATE_PATH, tmp_path / "out.xlsx", sgd_items(tmp_path, 3))
    found = anchors(out)
    assert [(a._from.col, a._from.row) for a in found] == [(1, 10), (1, 11), (1, 12)]
    assert [(a.ext.cx / EMU_PER_PIXEL, a.ext.cy / EMU_PER_PIXEL) for a in found] == [(376, 501)] * 3


def test_a_small_image_is_never_enlarged(tmp_path):
    ws = Workbook().active
    ws.row_dimensions[1].height = 400
    ws.column_dimensions["A"].width = 100
    path = tmp_path / "small.png"
    PILImage.new("RGB", (50, 50), "white").save(path, "PNG")
    image = Image(path)
    xlsx_writer._fit_image_to_cell(image, ws, 1, "A")
    assert (image.width, image.height) == (50, 50)


def test_one_image_keeps_the_receipt_numbers_and_the_template_has_no_image(tmp_path):
    assert load_workbook(lists.TEMPLATE_PATH)["Receipt"]._images == []
    out = xlsx_writer.write_claims(lists.TEMPLATE_PATH, tmp_path / "out.xlsx", sgd_items(tmp_path, 1))
    receipt = load_workbook(out)["Receipt"]
    assert len(receipt._images) == 1
    assert (receipt["A11"].value, receipt["A64"].value) == (1, 54)
    assert (receipt.row_dimensions[11].height, receipt.column_dimensions["B"].width) == (408.75, 114.67)
    assert load_workbook(lists.TEMPLATE_PATH)["Receipt"]._images == []


def test_images_of_a_used_template_are_removed(tmp_path):
    workbook = load_workbook(lists.TEMPLATE_PATH)
    workbook["Receipt"].add_image(Image(photo(tmp_path / "old.jpg", (40, 60))), "B20")
    used = tmp_path / "template.xlsx"
    workbook.save(used)
    assert len(load_workbook(used)["Receipt"]._images) == 1
    out = xlsx_writer.write_claims(used, tmp_path / "out.xlsx", sgd_items(tmp_path, 1))
    assert [(a._from.col, a._from.row) for a in anchors(out)] == [(1, 10)]


def test_54_receipts_fill_row_65_and_b64(tmp_path):
    out = xlsx_writer.write_claims(lists.TEMPLATE_PATH, tmp_path / "out.xlsx", sgd_items(tmp_path, 54, (40, 60)))
    assert load_workbook(out)["Expenses"]["A65"].value == 54
    found = anchors(out)
    assert len(found) == 54
    assert (found[-1]._from.col, found[-1]._from.row) == (1, 63)


def test_an_unreadable_image_raises_and_leaves_no_temp_file(tmp_path):
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not an image")
    out = tmp_path / "out.xlsx"
    out.write_bytes(b"earlier claim")
    claim = sgd_items(tmp_path, 1)[0][0]
    with pytest.raises(UnidentifiedImageError):
        xlsx_writer.write_claims(lists.TEMPLATE_PATH, out, [(claim, bad)])
    assert out.read_bytes() == b"earlier claim"
    assert list(tmp_path.glob(".claim-*")) == []
