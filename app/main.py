"""Expense claim extraction: the skeleton.

Upload one receipt image or PDF, Gemini reads it, the page lists the fields.
The tickets in docs/tickets/ add the rest of the claim flow.
"""
from __future__ import annotations

import mimetypes
import os
import re
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, HTMLResponse

import bi_rates
import lists
import pdf_pages
import vision

APP_DIR = Path(__file__).parent
UPLOADS_DIR = APP_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

# Used with fullmatch, so path and wildcard characters never reach the file system.
_RECEIPT_ID = re.compile(r"[A-Za-z0-9-]{1,64}")

app = FastAPI(title="Expense claim extraction")
# Requests whose Host is another machine are refused, which stops DNS-rebinding pages
# from driving the app.
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("RECEIPT_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
                 if h.strip()]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (APP_DIR / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict:
    cfg = vision.settings()
    return {"status": "ok", "model": cfg["model"], "gemini_key_set": bool(cfg["api_key"])}


@app.get("/api/categories")
def categories() -> list[str]:
    return lists.CATEGORIES


@app.get("/api/countries")
def countries() -> list[str]:
    return lists.COUNTRIES_OF_BOOKING


@app.get("/api/chargeable-options")
def chargeable_options() -> list[str]:
    return lists.CHARGEABLE_OPTIONS


@app.get("/api/lists")
def template_lists() -> dict:
    """The lists the page cannot hold itself: the template's names and the per-category values."""
    template = lists.template_lists()
    return {
        "clients": list(template.clients),
        "projects": list(template.projects),
        "validated_by": template.validated_by,
        "office_currency": lists.OFFICE_CURRENCY,
        "descriptions": {category: lists.description_for(category) for category in lists.CATEGORIES},
    }


@app.post("/api/extract")
async def extract(file: UploadFile = File(...)) -> dict:
    if not vision.settings()["api_key"]:
        raise HTTPException(status_code=500, detail=vision.MISSING_KEY_MESSAGE)
    receipt_id = str(uuid.uuid4())
    data = await file.read()
    # A PDF is recognised by its content; file name and content type play no part.
    from_pdf = pdf_pages.is_pdf(data)
    if from_pdf:
        try:
            pages = pdf_pages.render_pages(data)
        except pdf_pages.PdfError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        # Only the stacked picture is kept; the PDF itself is never written to disk.
        stored = pdf_pages.png_bytes(pdf_pages.stack(pages))
        (UPLOADS_DIR / f"{receipt_id}.png").write_bytes(stored)
        if len(pages) == 1:
            images = [("image/png", stored)]
        else:
            images = [("image/png", pdf_pages.png_bytes(page)) for page in pages]
    else:
        suffix = Path(file.filename or "receipt.jpg").suffix or ".jpg"
        (UPLOADS_DIR / f"{receipt_id}{suffix}").write_bytes(data)
        images = [(mimetypes.guess_type(f"receipt{suffix}")[0] or "image/jpeg", data)]
    try:
        extracted = vision.extract_receipt_images(images)
    except vision.ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "receipt_id": receipt_id,
        "image_url": f"/api/receipts/{receipt_id}/image",
        **extracted.as_dict(),
        "rendered_from_pdf": from_pdf,
        "pdf_pages_read": len(pages) if from_pdf else None,
    }


def _stored_image(receipt_id: str) -> Path | None:
    """The stored upload of a receipt: the first file, in sorted order, named after its id."""
    if not _RECEIPT_ID.fullmatch(receipt_id):
        return None
    return next(iter(sorted(UPLOADS_DIR.glob(f"{receipt_id}.*"))), None)


@app.get("/api/receipts/{receipt_id}/image")
def receipt_image(receipt_id: str) -> FileResponse:
    """The stored receipt image."""
    path = _stored_image(receipt_id)
    if path is None:
        raise HTTPException(status_code=404, detail="No stored image for this receipt; upload it again.")
    return FileResponse(path)


@app.get("/api/rates")
def rates(currency: str, year: int, month: int) -> dict:
    """The claim month's Sell rate. A plain def: Playwright's sync API cannot run in the event loop."""
    body = {"year": year, "month": month, "basis": bi_rates.RATE_RULE_TEXT[bi_rates.RATE_RULE],
            "rule": bi_rates.RATE_RULE}
    if currency.strip().upper() == "IDR":
        return {"currency": "IDR", "sell_rate_idr": 1.0, "days": None, **body}
    try:
        code = bi_rates.normalize_currency(currency)
    except bi_rates.UnsupportedCurrency as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        daily = bi_rates.daily_sell_rates(code, year, month)
        rate = bi_rates.apply_rule(daily)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not read Bank Indonesia's {currency} rate for {year:04d}-{month:02d}: {exc}",
        ) from exc
    return {"currency": code, "sell_rate_idr": rate, "days": len(daily), **body}
