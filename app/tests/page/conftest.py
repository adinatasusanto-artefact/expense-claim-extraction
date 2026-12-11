"""The page tests: the real app on 127.0.0.1, the real page in headless Chrome, both sources stubbed.

The browser runs in `browser_worker.py`, a separate process, so this process never imports
playwright (`test_bi_rates.py::test_importing_the_app_loads_no_playwright`).
"""
from __future__ import annotations

import base64
import itertools
import json
import mimetypes
import socket
import subprocess
import sys
import threading
from datetime import date
from pathlib import Path

import pytest

WORKER = Path(__file__).with_name("browser_worker.py")
OCTOBER_2026 = {"SGD": 14257.56, "MYR": 4488.46}
SHOP = {"vendor": "Shop", "date": "2026-10-05", "amount": 12.5, "currency": "MYR", "category": "Meal",
        "description": "Meals", "country_of_booking": "Malaysia", "remarks": "Lunch at Shop"}
INSTALL_HINT = ("The page tests need a browser: install Google Chrome, or run "
                "`app/.venv/bin/python3 -m playwright install chromium`.")
LISTS_READY = "document.documentElement.dataset.lists === 'ready'"


def _wire_files(files) -> list[dict]:
    return [{"name": name, "mime": mime, "data": base64.b64encode(data).decode("ascii")}
            for name, mime, data in files]


class Page:
    """One page in the worker's browser. A failed call raises AssertionError with the worker's message."""

    def __init__(self, browser: "Browser", tab: int):
        self._browser, self._tab = browser, tab

    def _call(self, op: str, **args):
        return self._browser.call(op, self._tab, **args)

    def close(self) -> None:
        self._call("close")

    # Actions
    def fill(self, sel: str, text: str) -> None:
        self._call("fill", sel=sel, text=text)

    def type(self, sel: str, text: str) -> None:
        """Key by key, as a user types."""
        self._call("type", sel=sel, text=text)

    def press(self, sel: str, key: str) -> None:
        self._call("press", sel=sel, key=key)

    def select(self, sel: str, choice: str | int) -> None:
        """By value or label, or by index."""
        self._call("select", sel=sel, choice=choice)

    def click(self, sel: str) -> None:
        self._call("click", sel=sel)

    def set_files(self, sel: str, files: list[tuple[str, str, bytes]]) -> None:
        """Each file is (name, mime type, bytes)."""
        self._call("set_files", sel=sel, files=_wire_files(files))

    def drop_files(self, sel: str, files: list[tuple[str, str, bytes]]) -> None:
        self._call("drop_files", sel=sel, files=_wire_files(files))

    def set_viewport(self, width: int, height: int) -> None:
        self._call("viewport", width=width, height=height)

    def reduce_motion(self, on: bool = True) -> None:
        """Emulates `prefers-reduced-motion: reduce`, or `no-preference` with on=False."""
        self._call("reduced_motion", on=on)

    # Reads
    def text(self, sel: str) -> str:
        return self._call("text", sel=sel)

    def texts(self, sel: str) -> list[str]:
        return self._call("texts", sel=sel)

    def value(self, sel: str) -> str:
        return self._call("value", sel=sel)

    def attr(self, sel: str, name: str) -> str | None:
        return self._call("attr", sel=sel, name=name)

    def options(self, sel: str) -> list[str]:
        return self._call("options", sel=sel)

    def count(self, sel: str) -> int:
        return self._call("count", sel=sel)

    def visible(self, sel: str) -> bool:
        return self._call("visible", sel=sel)

    def enabled(self, sel: str) -> bool:
        return self._call("enabled", sel=sel)

    def checked(self, sel: str) -> bool:
        return self._call("checked", sel=sel)

    def focused(self) -> str:
        """The active element's aria-label, else its id, else its text."""
        return self._call("focused")

    def eval(self, js: str):
        return self._call("eval", js=js)

    # Waits
    def wait(self, js: str) -> None:
        self._call("wait", js=js)

    def expect_text(self, sel: str, text: str) -> None:
        self._call("expect_text", sel=sel, text=text)

    def expect(self, sel: str, state: str) -> None:
        """State is visible, hidden, enabled, disabled, checked or unchecked."""
        self._call("expect", sel=sel, state=state)

    # Network
    def hold(self, regex: str) -> None:
        self._call("hold", regex=regex)

    def release(self, regex: str) -> None:
        self._call("release", regex=regex)

    def blocked(self) -> list[str]:
        return self._call("blocked")


class Browser:
    def __init__(self, log_path: Path):
        self._log = log_path.open("w", encoding="utf-8")
        self._process = subprocess.Popen(
            [sys.executable, str(WORKER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._log,
            text=True, encoding="utf-8")
        first = self._read()
        if not first["ok"]:
            self.stop()
            pytest.fail(f"{INSTALL_HINT} ({first['error']})", pytrace=False)

    def _read(self) -> dict:
        line = self._process.stdout.readline()
        if not line:
            raise AssertionError(f"the browser worker stopped; see {self._log.name}")
        return json.loads(line)

    def call(self, op: str, tab: int | None = None, **args):
        self._process.stdin.write(json.dumps({"op": op, "tab": tab, "args": args}) + "\n")
        self._process.stdin.flush()
        reply = self._read()
        if not reply["ok"]:
            raise AssertionError(reply["error"])
        return reply["result"]

    def open(self, url: str, ready: bool = True, hold: tuple[str, ...] | list[str] = ()) -> Page:
        """A new context and page. `hold` holds matching requests from the first one on.

        `ready` waits until the page has loaded the template lists.
        """
        page = Page(self, self.call("open", url=url, hold=list(hold)))
        if ready:
            page.wait(LISTS_READY)
        return page

    def stop(self) -> None:
        self._process.stdin.close()
        self._process.wait(timeout=10)
        self._log.close()


@pytest.fixture(scope="session")
def app_url():
    import uvicorn

    import main

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    server = uvicorn.Server(uvicorn.Config(main.app, lifespan="off", log_level="warning", loop="asyncio"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="session")
def browser(tmp_path_factory):
    worker = Browser(tmp_path_factory.mktemp("browser") / "worker.log")
    yield worker
    worker.stop()


@pytest.fixture
def page(browser, app_url):
    opened = browser.open(app_url)
    yield opened
    opened.close()


class BankIndonesia:
    """Stands in for `bi_rates.daily_sell_rates`: October 2026 for SGD and MYR, an outage otherwise."""

    def __init__(self):
        self.calls: list[tuple[str, int, int]] = []
        self._failing: set[str] = set()

    def fail(self, code: str) -> None:
        self._failing.add(code)

    def heal(self, code: str) -> None:
        self._failing.discard(code)

    def daily_sell_rates(self, currency: str, year: int, month: int, headless: bool = False) -> dict:
        self.calls.append((currency, year, month))
        if currency not in OCTOBER_2026 or (year, month) != (2026, 10) or currency in self._failing:
            raise RuntimeError("stubbed outage")
        return {date(2026, 10, day): OCTOBER_2026[currency] for day in range(1, 23)}


@pytest.fixture(autouse=True)
def bank_indonesia(monkeypatch):
    import bi_rates

    stub = BankIndonesia()
    monkeypatch.setattr(bi_rates, "daily_sell_rates", stub.daily_sell_rates)
    return stub


class Model:
    """Stands in for `vision.extract_receipt_images`. A reply is chosen by the uploaded bytes."""

    def __init__(self):
        self.calls: list = []
        self._default = None
        self._by_data: dict[bytes, object] = {}

    def _set(self, action, data: bytes | None) -> None:
        if data is None:
            self._default = action
        else:
            self._by_data[data] = action

    def reply(self, fields: dict, data: bytes | None = None) -> None:
        """The real parser reads the reply, as in test_extract.py."""
        import vision

        content = json.dumps(fields)
        self._set(lambda: vision.parse_extraction_response(content), data)

    def fail(self, detail: str, data: bytes | None = None) -> None:
        """The server answers 422 with this detail."""
        import vision

        def action():
            raise vision.ExtractionError(detail)

        self._set(action, data)

    def crash(self, data: bytes | None = None) -> None:
        """The server answers 500 without a detail."""
        def action():
            raise RuntimeError("stubbed crash")

        self._set(action, data)

    def extract_receipt_images(self, images, timeout=60):
        self.calls.append(images)
        action = self._by_data.get(images[0][1], self._default)
        if action is None:
            raise AssertionError("the model stub has no reply for this file")
        return action()


@pytest.fixture
def model(monkeypatch):
    import vision

    stub = Model()
    monkeypatch.setattr(vision, "extract_receipt_images", stub.extract_receipt_images)
    return stub


@pytest.fixture
def shop() -> dict:
    """A fresh copy of the reply of ticket criterion 6."""
    return dict(SHOP)


def mime_of(name: str) -> str:
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


@pytest.fixture
def add_receipts(page, model):
    """Adds one file per reply through the file input and waits until each has joined the table.

    Files go in one at a time, so row numbers follow the order of the replies. `at_once=True` chooses
    them in one go, as a user does; two readers then decide the order. Default bytes are
    `synthetic receipt <n>` and default names `receipt-<n>.png`, counted per test.
    """
    counter = itertools.count(1)

    def add(*replies: dict, data: list[bytes] | None = None, names: list[str] | None = None,
            at_once: bool = False) -> None:
        files = []
        for index, reply in enumerate(replies):
            number = next(counter)
            name = names[index] if names else f"receipt-{number}.png"
            content = data[index] if data else f"synthetic receipt {number}".encode()
            # The server reads a PDF as rendered pictures, so its reply cannot be chosen by its bytes.
            model.reply(reply, None if content.startswith(b"%PDF") else content)
            files.append((name, mime_of(name), content))
        for batch in ([files] if at_once else [[file] for file in files]):
            expected = page.count("tr.receipt") + len(batch)
            page.set_files("#files", batch)
            page.wait(f"document.querySelectorAll('tr.receipt').length === {expected}")

    return add
