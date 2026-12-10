"""Receipt field extraction with Gemini.

Calls Gemini through its OpenAI-compatible chat completions endpoint with the
API key from app/.env. Only the receipt image and the prompt are sent.
"""
from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

from lists import CATEGORIES, COUNTRIES_OF_BOOKING, description_for

load_dotenv(Path(__file__).parent / ".env")

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-3.5-flash"

MISSING_KEY_MESSAGE = "GEMINI_API_KEY is not set. Add it to app/.env."

PROMPT = (
    "You read one receipt. Reply with strict JSON only, no markdown fences, with these keys: "
    '{"vendor": string, "date": "YYYY-MM-DD", "amount": number, "currency": "3-letter code", '
    '"category": string, "country_of_booking": string, "remarks": string}. '
    "amount is the total paid. "
    f"category is exactly one value from this list, the single closest one: {CATEGORIES}. "
    "Never invent a new category, and always fill category, even when other fields are unreadable. "
    "Restaurant meals and food delivery orders are always the category Meal. "
    "For a hotel stay, date is the check-in date; when the receipt shows no stay dates, "
    "use the payment or booking date. "
    "country_of_booking is the receipt's country: the country of the vendor or venue the receipt "
    "comes from (its address or where it operates), never the payer's country and never the country "
    f"of the payment currency. It is one value from this list, or null when none fits: {COUNTRIES_OF_BOOKING}. "
    "Use null for any other field the receipt does not show or that is unreadable. "
    "remarks is one short natural phrase under 80 characters that says what the expense was and "
    "names the vendor, for example \"KLIA Ekspres train, KL Sentral to KLIA T1\" or "
    "\"Lunch at O'Briens, KLIA airport\". Leave out the payment method, card details, tax, VAT, "
    "service charges, totals, and receipt, booking or order numbers. "
    "State only what the receipt shows."
)

# Remark fragments a finance reviewer does not need: payment, tax and reference details.
_REMARK_NOISE = re.compile(
    r"\b(card|visa|master ?card|amex|debit|credit|ending|paid|payment|cash|qris|gopay|ovo|grabpay|"
    r"virtual account|tax|vat|ppn|gst|sst|service (fee|charge)|incl|receipt|ref|reference|"
    r"booking (no|number|code|ref)|order (id|no|number)|invoice|transaction)\b|#|\d{6,}",
    re.IGNORECASE,
)
_VENDOR_WORD = re.compile(r"[\w']{3,}")


class ExtractionError(RuntimeError):
    """The receipt could not be read. The message is shown to the user."""


class InvalidCategory(ExtractionError):
    """The model named a category the claim template does not have."""


@dataclass
class ExtractedReceipt:
    vendor: str | None
    date: Any  # date, amount and currency hold the model's JSON value as given
    amount: Any
    currency: Any
    category: str
    description: str
    country_of_booking: str | None
    remarks: str | None
    raw_response: str = ""

    def as_dict(self) -> dict:
        """The fields of the HTTP response; the model's raw reply stays out."""
        fields = asdict(self)
        del fields["raw_response"]
        return fields


def settings() -> dict:
    """Read at call time so tests and a changed .env take effect."""
    return {
        "api_key": os.environ.get("GEMINI_API_KEY", "").strip(),
        "model": os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL,
        "base_url": (os.environ.get("GEMINI_BASE_URL", "").strip() or DEFAULT_BASE_URL).rstrip("/"),
    }


def extract_receipt_images(images: list[tuple[str, bytes]], timeout: int = 60) -> ExtractedReceipt:
    """Sends one receipt as one or more (media_type, bytes) images."""
    cfg = settings()
    if not cfg["api_key"]:
        raise ExtractionError(MISSING_KEY_MESSAGE)
    if not images:
        raise ExtractionError("No receipt image to read.")
    prompt = PROMPT
    if len(images) > 1:
        prompt += f" The {len(images)} images are consecutive pages of this one receipt."
    content = [{"type": "text", "text": prompt}] + [
        {"type": "image_url",
         "image_url": {"url": f"data:{media_type};base64,{base64.b64encode(data).decode()}"}}
        for media_type, data in images
    ]
    payload = {
        "model": cfg["model"],
        "messages": [{"role": "user", "content": content}],
        "response_format": {"type": "json_object"},
    }
    try:
        response = requests.post(
            f"{cfg['base_url']}/chat/completions",
            headers={"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"},
            json=payload,
            timeout=timeout,
        )
    except requests.ConnectionError as exc:
        raise ExtractionError(
            f"Can't reach Gemini at {cfg['base_url']}. Check the network connection and press Retry.") from exc
    except requests.RequestException as exc:
        # Only the class name: the exception text can carry the key.
        raise ExtractionError(f"Gemini could not read the receipt: {type(exc).__name__}") from exc
    if response.status_code != 200:
        raise ExtractionError(f"Gemini could not read the receipt: {response.status_code}: {_error_text(response)}")
    try:
        text = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ExtractionError("Gemini sent an answer without content.") from exc
    return parse_extraction_response(text)


def _error_text(response: requests.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200]
    if isinstance(body, list) and body:
        body = body[0]
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return str(error.get("message", ""))[:200]
    return str(body)[:200]


def parse_extraction_response(content: str) -> ExtractedReceipt:
    """Pure parsing step: unit-tested without a network call.

    Valid JSON that is no object, or an object without a category key, is not caught here:
    the request ends with status 500 and the page shows its fallback text.
    """
    text = (content or "").strip()
    if text.startswith("```"):
        text = text.strip("`").strip().removeprefix("json")
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ExtractionError(f"Model response was not valid JSON: {content!r}") from exc

    category = _category(data["category"])
    vendor = _text(data.get("vendor"))
    remarks = _text(data.get("remarks"))
    return ExtractedReceipt(
        vendor=vendor,
        date=data.get("date"),
        amount=data.get("amount"),
        currency=data.get("currency"),
        category=category,
        description=description_for(category),
        country_of_booking=_listed(data.get("country_of_booking"), COUNTRIES_OF_BOOKING),
        remarks=_name_vendor(vendor, _filter_remarks(remarks) if remarks else ""),
        raw_response=content,
    )


def _category(value) -> str:
    category = _listed(value, CATEGORIES)
    if category is None:
        raise InvalidCategory(
            f"Model returned category '{value}', which is not one of the template's fixed values: {CATEGORIES}")
    return category


def _listed(value, allowed: list[str]) -> str | None:
    """The list's spelling of a value that matches it case-insensitively, else None."""
    if not isinstance(value, str):
        return None
    wanted = value.strip().lower()
    return next((item for item in allowed if item.lower() == wanted), None)


def _filter_remarks(text: str) -> str:
    parts = [p.strip() for p in re.split(r";|,(?!\d)", text) if p.strip()]  # "Rp50,000" stays whole
    kept = [p for p in parts if not _REMARK_NOISE.search(p)]
    return ", ".join(kept) if kept else text.strip()


def _name_vendor(vendor: str | None, remarks: str) -> str | None:
    """Remarks that do not name the vendor get the vendor in front."""
    if not vendor:
        return remarks or None
    if not remarks:
        return vendor
    name = vendor.lower().replace("\u2019", "'")
    word = _VENDOR_WORD.search(name)
    first_word = word.group() if word else name[:8]
    if first_word in remarks.lower().replace("\u2019", "'"):
        return remarks
    return f"{vendor}: {remarks}"


def _text(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None
