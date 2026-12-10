import json

import pytest
import requests

import lists
import vision


class FakeResponse:
    def __init__(self, status_code=200, body=None, text=""):
        self.status_code = status_code
        self._body = body
        self.text = text

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


def answer(content):
    return FakeResponse(body={"choices": [{"message": {"content": content}}]})


GOOD = '{"vendor": "Kopi Satu", "date": "2026-10-03", "amount": 18.5, "currency": "myr", "category": "Coffee", "remarks": "Coffee at Kopi Satu"}'


def test_parse_reads_the_five_fields():
    result = vision.parse_extraction_response(GOOD)
    assert result.as_dict() == {
        "vendor": "Kopi Satu", "date": "2026-10-03", "amount": 18.5, "currency": "myr",
        "category": "Coffee", "description": "Meals", "country_of_booking": None,
        "remarks": "Coffee at Kopi Satu",
    }


def test_parse_accepts_a_fenced_answer():
    assert vision.parse_extraction_response(f"```json\n{GOOD}\n```").vendor == "Kopi Satu"


def test_parse_turns_bad_values_into_none():
    result = vision.parse_extraction_response(
        '{"vendor": " ", "date": "3 Oct 2026", "amount": "1,250.00", "currency": null, "category": "Taxi", '
        '"remarks": null}')
    assert result.as_dict() == {
        "vendor": None, "date": "3 Oct 2026", "amount": "1,250.00", "currency": None,
        "category": "Taxi", "description": "Transport", "country_of_booking": None, "remarks": None,
    }


@pytest.mark.parametrize("content", ["not json", ""])
def test_parse_refuses_an_answer_that_is_no_json_object(content):
    with pytest.raises(vision.ExtractionError):
        vision.parse_extraction_response(content)


def test_request_goes_to_gemini_with_key_model_and_image(monkeypatch):
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(url=url, headers=headers, json=json)
        return answer(GOOD)

    monkeypatch.setattr(vision.requests, "post", fake_post)
    result = vision.extract_receipt_images([("image/png", b"png-bytes")])

    assert result.amount == 18.5
    assert seen["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer test-key"
    assert seen["json"]["model"] == "gemini-3.5-flash"
    parts = seen["json"]["messages"][0]["content"]
    assert parts[0]["type"] == "text"
    assert parts[1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_model_and_endpoint_come_from_the_environment(monkeypatch):
    seen = {}
    monkeypatch.setenv("GEMINI_MODEL", "other-model")
    monkeypatch.setenv("GEMINI_BASE_URL", "http://127.0.0.1:9999/v1/")
    monkeypatch.setattr(vision.requests, "post",
                        lambda url, headers, json, timeout: seen.update(url=url, model=json["model"]) or answer(GOOD))
    vision.extract_receipt_images([("image/png", b"x")])
    assert seen == {"url": "http://127.0.0.1:9999/v1/chat/completions", "model": "other-model"}


def test_missing_key_is_reported_before_any_call(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(vision.ExtractionError, match="GEMINI_API_KEY"):
        vision.extract_receipt_images([("image/png", b"x")])


def test_gemini_error_status_carries_its_message(monkeypatch):
    monkeypatch.setattr(vision.requests, "post", lambda *a, **k: FakeResponse(
        status_code=400, body=[{"error": {"message": "API key not valid."}}]))
    with pytest.raises(vision.ExtractionError, match="400: API key not valid"):
        vision.extract_receipt_images([("image/png", b"x")])


def test_connection_failure_hides_the_key(monkeypatch):
    def boom(*args, **kwargs):
        raise requests.ConnectionError("Bearer test-key refused")

    monkeypatch.setattr(vision.requests, "post", boom)
    with pytest.raises(vision.ExtractionError) as info:
        vision.extract_receipt_images([("image/png", b"x")])
    assert "test-key" not in str(info.value)
    assert str(info.value) == ("Can't reach Gemini at https://generativelanguage.googleapis.com/v1beta/openai. "
                               "Check the network connection and press Retry.")


def parse(**fields):
    return vision.parse_extraction_response(json.dumps(fields))


def test_parse_applies_category_description_and_remarks_rules():
    result = vision.parse_extraction_response(
        '{"vendor": "KLIA Ekspres", "date": "2026-10-22", "amount": 55, "currency": "MYR", '
        '"category": "Transportation fee", "remarks": "Airport train, KL Sentral to Terminal 1; paid by card 5540"}')
    assert (result.category, result.description) == ("Transportation fee", "Transport")
    assert result.remarks == "KLIA Ekspres: Airport train, KL Sentral to Terminal 1"


@pytest.mark.parametrize("vendor, remarks, expected", [
    ("Traveloka", "Traveloka: flights JKT-SIN 5 Oct and SIN-JKT 9 Oct, Rp50,000 service fee incl. PPN, "
                  "paid Bank Virtual Account, receipt #1234567890123456789",
     "Traveloka: flights JKT-SIN 5 Oct and SIN-JKT 9 Oct"),
    ("Massuro T3I 02", "Nasi goreng at Massuro, Soekarno-Hatta Terminal 3",
     "Nasi goreng at Massuro, Soekarno-Hatta Terminal 3"),
    ("Fore Coffee", "Iced latte at Fore Coffee; paid BCA", "Iced latte at Fore Coffee"),
    ("O'Briens", "Lunch at O'Briens, KLIA airport", "Lunch at O'Briens, KLIA airport"),
    ("O\u2019Briens", "Lunch at O'Briens, KLIA airport", "Lunch at O'Briens, KLIA airport"),
    ("7-11", "Water at 7-11", "Water at 7-11"),
    ("Kopi Satu", "Paid by Visa", "Kopi Satu: Paid by Visa"),
    ("Kopi Satu", None, "Kopi Satu"),
    (None, "Taxi to the office", "Taxi to the office"),
    (None, None, None),
])
def test_remarks_drop_noise_and_name_the_vendor(vendor, remarks, expected):
    assert parse(vendor=vendor, category="Meal", remarks=remarks).remarks == expected


def test_coffee_receipt_is_described_as_meals():
    result = parse(vendor="Fore Coffee", category="Coffee", remarks="Iced latte at Fore Coffee; paid BCA")
    assert result.description == "Meals"


def test_category_matches_case_insensitively_and_null_fields_stay_none():
    result = parse(vendor=None, date=None, amount=None, currency=None, category="coffee",
                   country_of_booking=None, remarks=None)
    assert result.category == "Coffee"
    assert (result.vendor, result.date, result.amount, result.currency, result.country_of_booking,
            result.remarks) == (None,) * 6
    assert parse(category=" taxi ").category == "Taxi"


@pytest.mark.parametrize("category", ["Snacks", None, 5, "  "])
def test_category_outside_the_list_raises_invalid_category(category):
    with pytest.raises(vision.InvalidCategory) as info:
        parse(category=category)
    if category == "Snacks":
        assert str(info.value) == ("Model returned category 'Snacks', which is not one of the template's "
                                   "fixed values: " + str(lists.CATEGORIES))


def test_reply_that_is_not_json_is_quoted_in_the_error():
    with pytest.raises(vision.ExtractionError) as info:
        vision.parse_extraction_response("not json at all")
    assert str(info.value) == "Model response was not valid JSON: 'not json at all'"


@pytest.mark.parametrize("opening", ["```json", "```"])
def test_fenced_reply_parses(opening):
    assert vision.parse_extraction_response(f'{opening}\n{{"category": "Hotel"}}\n```').category == "Hotel"


@pytest.mark.parametrize("content", ["[1, 2]", '{"vendor": "Kopi Satu"}'])
def test_valid_json_that_is_no_object_or_lacks_category_is_not_caught(content):
    with pytest.raises(Exception) as info:
        vision.parse_extraction_response(content)
    assert not isinstance(info.value, vision.ExtractionError)


def test_country_matches_case_insensitively_else_none():
    assert parse(category="Taxi", country_of_booking="malaysia").country_of_booking == "Malaysia"
    assert parse(category="Taxi", country_of_booking=" SINGAPORE ").country_of_booking == "Singapore"
    assert parse(category="Taxi", country_of_booking="Brazil").country_of_booking is None
    assert parse(category="Taxi", country_of_booking=None).country_of_booking is None
    assert parse(category="Taxi").country_of_booking is None


@pytest.mark.parametrize("vendor", [" ", 7])
def test_vendor_that_is_blank_or_not_text_is_none(vendor):
    assert parse(category="Taxi", vendor=vendor).vendor is None


def test_raw_response_keeps_the_reply_outside_as_dict():
    result = vision.parse_extraction_response(GOOD)
    assert result.raw_response == GOOD
    assert "raw_response" not in result.as_dict()


def test_prompt_embeds_both_lists_and_states_the_rules():
    assert str(lists.CATEGORIES) in vision.PROMPT
    assert str(lists.COUNTRIES_OF_BOOKING) in vision.PROMPT
    for rule in ["country_of_booking", "YYYY-MM-DD", "check-in", "Meal", "null", "80 characters"]:
        assert rule in vision.PROMPT


@pytest.mark.parametrize("count", [1, 2, 3])
def test_text_part_names_consecutive_pages_when_there_are_several(monkeypatch, count):
    seen = {}
    monkeypatch.setattr(vision.requests, "post",
                        lambda url, headers, json, timeout: seen.update(json=json) or answer(GOOD))
    vision.extract_receipt_images([("image/png", b"x")] * count)
    parts = seen["json"]["messages"][0]["content"]
    assert len(parts) == count + 1
    suffix = "" if count == 1 else f" The {count} images are consecutive pages of this one receipt."
    assert parts[0]["text"] == vision.PROMPT + suffix


def test_no_image_is_refused():
    with pytest.raises(vision.ExtractionError) as info:
        vision.extract_receipt_images([])
    assert str(info.value) == "No receipt image to read."


def test_missing_key_message_says_where_the_key_goes(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(vision.ExtractionError) as info:
        vision.extract_receipt_images([("image/png", b"x")])
    assert str(info.value) == vision.MISSING_KEY_MESSAGE == "GEMINI_API_KEY is not set. Add it to app/.env."


def test_error_status_reads_as_could_not_read_the_receipt(monkeypatch):
    monkeypatch.setattr(vision.requests, "post", lambda *a, **k: FakeResponse(
        status_code=400, body=[{"error": {"message": "API key not valid."}}]))
    with pytest.raises(vision.ExtractionError) as info:
        vision.extract_receipt_images([("image/png", b"x")])
    assert str(info.value) == "Gemini could not read the receipt: 400: API key not valid."


def test_other_request_failure_names_only_the_error_class(monkeypatch):
    def boom(*args, **kwargs):
        raise requests.ReadTimeout("Bearer test-key timed out")

    monkeypatch.setattr(vision.requests, "post", boom)
    with pytest.raises(vision.ExtractionError) as info:
        vision.extract_receipt_images([("image/png", b"x")])
    assert str(info.value) == "Gemini could not read the receipt: ReadTimeout"
