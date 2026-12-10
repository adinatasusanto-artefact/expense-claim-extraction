import io

import pypdfium2
import pytest
from PIL import Image

import pdf_pages

OPEN_FAILURE = ("Can't open this PDF: it is damaged or password-protected. "
                "Save or screenshot the receipt as an image and upload that.")


def blank_pdf(pages: int, width: int = 200, height: int = 300) -> bytes:
    document = pypdfium2.PdfDocument.new()
    try:
        for _ in range(pages):
            document.new_page(width, height).close()
        buffer = io.BytesIO()
        document.save(buffer)
    finally:
        document.close()
    return buffer.getvalue()


def test_five_page_pdf_renders_its_first_three_pages_at_144_dpi():
    pages = pdf_pages.render_pages(blank_pdf(5))
    assert [(page.size, page.mode) for page in pages] == [((400, 600), "RGB")] * 3
    assert pdf_pages.stack(pages).size == (400, 1800)


def test_one_page_pdf_renders_one_image_that_stack_returns_unchanged():
    pages = pdf_pages.render_pages(blank_pdf(1))
    assert [page.size for page in pages] == [(400, 600)]
    assert pdf_pages.stack(pages) is pages[0]


def test_max_pages_and_scale_are_honoured():
    pages = pdf_pages.render_pages(blank_pdf(2), max_pages=1, scale=1.0)
    assert [page.size for page in pages] == [(200, 300)]


def test_stack_pastes_pages_top_to_bottom_on_white():
    stacked = pdf_pages.stack([Image.new("RGB", (100, 50), "black"), Image.new("L", (200, 30), 0)])
    assert (stacked.size, stacked.mode) == ((200, 80), "RGB")
    assert stacked.getpixel((0, 0)) == (0, 0, 0)
    assert stacked.getpixel((150, 10)) == (255, 255, 255)
    assert stacked.getpixel((150, 60)) == (0, 0, 0)


def test_png_bytes_is_a_png_of_the_image():
    data = pdf_pages.png_bytes(Image.new("RGB", (40, 20), "white"))
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert Image.open(io.BytesIO(data)).size == (40, 20)


def test_is_pdf_looks_for_the_header_in_the_first_1024_bytes():
    assert pdf_pages.is_pdf(b"%PDF-1.4")
    assert pdf_pages.is_pdf(b"x" * 1019 + b"%PDF-1.4")
    assert not pdf_pages.is_pdf(b"x" * 1020 + b"%PDF-1.4")
    assert not pdf_pages.is_pdf(b"plain bytes")


def test_damaged_pdf_raises_pdf_error_with_advice():
    with pytest.raises(pdf_pages.PdfError) as info:
        pdf_pages.render_pages(b"%PDF-1.4 not really a pdf")
    assert str(info.value) == OPEN_FAILURE
    assert issubclass(pdf_pages.PdfError, ValueError)


def test_pdf_with_junk_before_its_header_is_a_pdf_and_renders():
    data = b"J" * 40 + blank_pdf(1)
    assert pdf_pages.is_pdf(data)
    assert [page.size for page in pdf_pages.render_pages(data)] == [(400, 600)]


class EmptyDocument:
    """A document that opens with no pages. PDFium 5 refuses to open such a file, so no real bytes reach this."""
    closed = []

    def __init__(self, data):
        pass

    def __len__(self):
        return 0

    def close(self):
        EmptyDocument.closed.append(True)


def test_pdf_without_pages_raises_pdf_error_and_is_closed(monkeypatch):
    monkeypatch.setattr(EmptyDocument, "closed", [])
    monkeypatch.setattr(pdf_pages.pdfium, "PdfDocument", EmptyDocument)
    with pytest.raises(pdf_pages.PdfError) as info:
        pdf_pages.render_pages(b"%PDF-1.4")
    assert str(info.value) == "This PDF has no pages."
    assert EmptyDocument.closed == [True]


def test_document_and_pages_are_closed_after_rendering(monkeypatch):
    data = blank_pdf(2)  # built before the spy replaces the document class
    closed = []
    real = pdf_pages.pdfium.PdfDocument

    class Spy(real):
        def close(self):
            closed.append("document")
            super().close()

        def __getitem__(self, index):
            page = super().__getitem__(index)
            close = page.close
            page.close = lambda **kwargs: closed.append("page") or close(**kwargs)
            return page

    monkeypatch.setattr(pdf_pages.pdfium, "PdfDocument", Spy)
    pdf_pages.render_pages(data)
    assert closed == ["page", "page", "document"]
