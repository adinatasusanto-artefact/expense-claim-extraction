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

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-3.5-flash"

_PROMPT = (
    "You read one receipt image. Reply with strict JSON only, no markdown fences, "
    "with these keys: "
    '{"vendor": string, "date": "YYYY-MM-DD", "amount": number, '
    '"currency": "3-letter code", "remarks": string}. '
    "amount is the total paid. remarks is one short phrase (under 80 characters) "
    "that says what the expense was. Use null for a field the receipt does not show. "
    "State only what the receipt shows."
)

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ExtractionError(RuntimeError):
    """The receipt could not be read. The message is shown to the user."""


@dataclass
class ExtractedReceipt:
    vendor: str | None
    date: str | None
    amount: float | None
    currency: str | None
    remarks: str | None

    def as_dict(self) -> dict:
        return asdict(self)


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
        raise ExtractionError("GEMINI_API_KEY is empty. Put the key in app/.env and restart the app.")
    if not images:
        raise ExtractionError("No receipt image to read.")
    content = [{"type": "text", "text": _PROMPT}] + [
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
    except requests.RequestException as exc:
        raise ExtractionError(f"Can't reach Gemini at {cfg['base_url']}: {type(exc).__name__}.") from exc
    if response.status_code != 200:
        raise ExtractionError(f"Gemini answered {response.status_code}: {_error_text(response)}")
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
    """Pure parsing step: unit-tested without a network call."""
    text = _FENCE.sub("", (content or "").strip()).strip()
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ExtractionError("Gemini's answer was not JSON.") from exc
    if not isinstance(data, dict):
        raise ExtractionError("Gemini's answer was not a JSON object.")

    amount = data.get("amount")
    if isinstance(amount, str):
        try:
            amount = float(amount.replace(",", ""))
        except ValueError:
            amount = None
    elif isinstance(amount, bool) or not isinstance(amount, (int, float)):
        amount = None

    date = data.get("date")
    if not (isinstance(date, str) and _DATE.match(date)):
        date = None

    currency = data.get("currency")
    currency = currency.strip().upper() if isinstance(currency, str) and currency.strip() else None

    return ExtractedReceipt(
        vendor=_text(data.get("vendor")),
        date=date,
        amount=float(amount) if amount is not None else None,
        currency=currency,
        remarks=_text(data.get("remarks")),
    )


def _text(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None
