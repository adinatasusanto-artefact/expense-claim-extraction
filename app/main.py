"""Expense claim extraction: the skeleton.

Upload one receipt image or PDF, Gemini reads it, the page lists the fields.
The tickets in docs/tickets/ add the rest of the claim flow.
"""
from __future__ import annotations

import mimetypes
import os
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel

import bi_rates
import lists
import pdf_pages
import vision
import xlsx_writer

APP_DIR = Path(__file__).parent
UPLOADS_DIR = APP_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
# The claim files the app built, one per download name. Request threads share the folder.
OUTPUTS_DIR = APP_DIR / "outputs"
OUTPUTS_DIR.mkdir(exist_ok=True)
_OUTPUTS_LOCK = threading.Lock()
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# In a claim file name these become hyphens: the space, the path separators and the control characters.
_UNSAFE_IN_FILE_NAME = re.compile(r"[ /\\\x00-\x1f\x7f]")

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


class ClaimItemRequest(BaseModel):
    receipt_id: str
    receipt_date: str
    description: str
    actual_currency: str
    amount_actual: float
    category: str
    country_of_booking: str | None = None
    client: str | None = None
    project: str | None = None
    project_code: str | None = None
    chargeable: str | None = None
    chargeable_other_entity: str | None = None
    remarks: str | None = None


class ClaimsRequest(BaseModel):
    employee_name: str
    office: str
    claim_month: str
    target_currency: str = "SGD"
    payout_currency: str | None = None
    validated_by: str | None = None
    business_director: str | None = None
    director: str | None = None
    items: list[ClaimItemRequest]


class ClaimRequest(ClaimItemRequest):
    employee_name: str
    office: str
    target_currency: str = "SGD"


def _checked_item(item: ClaimItemRequest, employee_name: str, office: str,
                  target_currency: str) -> tuple[xlsx_writer.Claim, Path]:
    """One receipt as a claim row with its stored image. The image is checked first, then the date, then the lists."""
    image = _stored_image(item.receipt_id)
    if image is None:
        raise HTTPException(status_code=404,
                            detail=f"Receipt image not found for {item.receipt_id}; upload it again.")
    try:
        receipt_date = datetime.strptime(item.receipt_date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="date must be YYYY-MM-DD") from exc
    try:
        claim = xlsx_writer.Claim(
            employee_name=employee_name, office=office, receipt_date=receipt_date, description=item.description,
            actual_currency=item.actual_currency, amount_actual=item.amount_actual, category=item.category,
            target_currency=target_currency, country_of_booking=item.country_of_booking, client=item.client,
            project=item.project, project_code=item.project_code, chargeable=item.chargeable,
            chargeable_other_entity=item.chargeable_other_entity, remarks=item.remarks)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return claim, image


def _claim_file_name(employee_name: str, month: str, tail: str) -> str:
    """The saved name and the download name. No employee name can lead out of the outputs folder."""
    return f"{_UNSAFE_IN_FILE_NAME.sub('-', employee_name)}-{month}-{tail}.xlsx"


def _content_disposition(name: str) -> str:
    """As Starlette's FileResponse builds it: a plain name quoted, any other name percent-encoded."""
    encoded = quote(name)
    if encoded == name:
        return f'attachment; filename="{name}"'
    return f"attachment; filename*=utf-8''{encoded}"


def _claim_file_response(header: xlsx_writer.ClaimHeader, items: list[tuple[xlsx_writer.Claim, Path]],
                         name: str) -> Response:
    """Builds the claim file in the outputs folder and answers with its bytes.

    The lock covers the write and the read back, so a request with the same file name never
    answers with another request's file.
    """
    try:
        with _OUTPUTS_LOCK:
            OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
            content = xlsx_writer.write_claims(lists.TEMPLATE_PATH, OUTPUTS_DIR / name, items, header).read_bytes()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not build the claim file: {exc}") from exc
    return Response(content, media_type=XLSX_MEDIA_TYPE, headers={"Content-Disposition": _content_disposition(name)})


@app.post("/api/claims")
def post_claims(request: ClaimsRequest) -> Response:
    """The whole claim as one Excel file. A plain def: the build may wait for a Bank Indonesia read."""
    if not request.items:
        raise HTTPException(status_code=422, detail="At least one receipt is required.")
    try:
        year, month = (int(part) for part in request.claim_month.split("-"))
        header = xlsx_writer.ClaimHeader(
            employee_name=request.employee_name, office=request.office, claim_year=year, claim_month=month,
            target_currency=request.target_currency, payout_currency=request.payout_currency,
            validated_by=request.validated_by, business_director=request.business_director,
            director=request.director)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"claim_month must be YYYY-MM: {exc}") from exc
    items = [_checked_item(item, request.employee_name, request.office, request.target_currency)
             for item in request.items]
    name = _claim_file_name(request.employee_name, f"{year:04d}-{month:02d}", f"{len(items)}receipts")
    return _claim_file_response(header, items, name)


@app.post("/api/claim")
def post_claim(request: ClaimRequest) -> Response:
    """One receipt as a claim file: its month is the receipt's month, its payout currency the office's."""
    claim, image = _checked_item(request, request.employee_name, request.office, request.target_currency)
    header = xlsx_writer.ClaimHeader.from_first_claim(claim)
    name = _claim_file_name(request.employee_name, f"{claim.receipt_date:%Y-%m}", request.receipt_id[:8])
    return _claim_file_response(header, [(claim, image)], name)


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
