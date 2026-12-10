"""PDF receipts as page images.

Gemini reads images, so the first pages of a PDF are rendered with PDFium. PDFium is
not thread-safe: call these functions from one thread only.
"""
from __future__ import annotations

import io

import pypdfium2 as pdfium
from PIL import Image

MAX_PAGES = 3
SCALE = 2.0  # 144 dpi: a PDF point is 1/72 inch

_OPEN_FAILURE = ("Can't open this PDF: it is damaged or password-protected. "
                 "Save or screenshot the receipt as an image and upload that.")


class PdfError(ValueError):
    """The PDF could not be read. The message is shown to the user."""


def is_pdf(data: bytes) -> bool:
    return b"%PDF-" in data[:1024]


def render_pages(data: bytes, max_pages: int = MAX_PAGES, scale: float = SCALE) -> list[Image.Image]:
    """Pages 1 to max_pages, in order, as RGB images."""
    try:
        document = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise PdfError(_OPEN_FAILURE) from exc
    try:
        if len(document) == 0:
            raise PdfError("This PDF has no pages.")
        return [_render(document, index, scale) for index in range(min(len(document), max_pages))]
    except pdfium.PdfiumError as exc:
        raise PdfError(_OPEN_FAILURE) from exc
    finally:
        document.close()


def _render(document: pdfium.PdfDocument, index: int, scale: float) -> Image.Image:
    page = document[index]
    try:
        bitmap = page.render(scale=scale)
        try:
            return bitmap.to_pil().convert("RGB")  # convert copies, so the image outlives the bitmap
        finally:
            bitmap.close()
    finally:
        page.close()


def stack(pages: list[Image.Image]) -> Image.Image:
    """One picture of all pages, top to bottom at the left edge on white. One page stays as it is."""
    if len(pages) == 1:
        return pages[0]
    stacked = Image.new("RGB", (max(page.width for page in pages), sum(page.height for page in pages)), "white")
    top = 0
    for page in pages:
        stacked.paste(page, (0, top))
        top += page.height
    return stacked


def png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
