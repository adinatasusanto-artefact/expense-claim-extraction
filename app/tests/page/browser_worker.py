"""Drives headless Chrome for the page tests, one JSON line in and one JSON line out.

It runs as its own process, so the pytest process never imports playwright. Every request that
leaves 127.0.0.1 is aborted and recorded.
"""
from __future__ import annotations

import base64
import json
import re
import sys

TIMEOUT_MS = 5000
OFF_LOOPBACK = re.compile(r"^https?://(?!127\.0\.0\.1:)")
_FOCUSED = """() => {
    const el = document.activeElement;
    if (!el) return '';
    return el.getAttribute('aria-label') || el.id || (el.textContent || '').trim();
}"""
_DATA_TRANSFER = """files => {
    const transfer = new DataTransfer();
    for (const file of files) {
        const bytes = Uint8Array.from(atob(file.data), c => c.charCodeAt(0));
        transfer.items.add(new File([bytes], file.name, {type: file.mime}));
    }
    return transfer;
}"""
_OPTION_VALUES = "el => [...el.options].map(o => o.value)"
_OPTION_TEXTS = "el => [...el.options].map(o => o.textContent.trim())"


class Tab:
    """One browser context with one page, its held requests and its blocked requests."""

    def __init__(self, browser, expect):
        self.expect = expect
        self.context = browser.new_context()
        self.context.set_default_timeout(TIMEOUT_MS)
        self.page = self.context.new_page()
        self.blocked: list[str] = []
        self.errors: list[str] = []
        self.holds: dict[str, tuple] = {}
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.route(OFF_LOOPBACK, self._block)

    def _block(self, route):
        self.blocked.append(route.request.url)
        route.abort()

    def hold(self, regex: str) -> None:
        pattern, held = re.compile(regex), []

        def keep(route):
            held.append(route)

        self.holds[regex] = (pattern, keep, held)
        self.page.route(pattern, keep)

    def release(self, regex: str) -> None:
        pattern, handler, held = self.holds.pop(regex)
        # A request whose route event arrives after this line continues by itself.
        self.page.unroute(pattern, handler)
        for route in held:
            route.continue_()

    def first(self, selector: str):
        return self.page.locator(selector).first

    def run(self, op: str, a: dict):  # noqa: C901 - one flat command table
        page = self.page
        if op == "goto":
            return page.goto(a["url"]) and None
        if op == "fill":
            return page.fill(a["sel"], a["text"])
        if op == "type":
            return self.first(a["sel"]).press_sequentially(a["text"])
        if op == "press":
            return page.press(a["sel"], a["key"])
        if op == "click":
            return page.click(a["sel"])
        if op == "select":
            choice = a["choice"]
            if isinstance(choice, int):
                return page.select_option(a["sel"], index=choice) and None
            if choice in self.first(a["sel"]).evaluate(_OPTION_VALUES):
                return page.select_option(a["sel"], value=choice) and None
            return page.select_option(a["sel"], label=choice) and None
        if op == "set_files":
            files = [{"name": f["name"], "mimeType": f["mime"], "buffer": base64.b64decode(f["data"])}
                     for f in a["files"]]
            return page.set_input_files(a["sel"], files)
        if op == "drop_files":
            transfer = page.evaluate_handle(_DATA_TRANSFER, a["files"])
            return page.dispatch_event(a["sel"], "drop", {"dataTransfer": transfer})
        if op == "text":
            return self.first(a["sel"]).inner_text().strip()
        if op == "texts":
            return [text.strip() for text in page.locator(a["sel"]).all_inner_texts()]
        if op == "value":
            return self.first(a["sel"]).input_value()
        if op == "attr":
            return self.first(a["sel"]).get_attribute(a["name"])
        if op == "options":
            return self.first(a["sel"]).evaluate(_OPTION_TEXTS)
        if op == "count":
            return page.locator(a["sel"]).count()
        if op == "visible":
            return self.first(a["sel"]).is_visible()
        if op == "enabled":
            return self.first(a["sel"]).is_enabled()
        if op == "checked":
            return self.first(a["sel"]).is_checked()
        if op == "focused":
            return page.evaluate(_FOCUSED)
        if op == "eval":
            return page.evaluate(a["js"])
        if op == "wait":
            return page.wait_for_function(a["js"]) and None
        if op == "expect_text":
            return self.expect(self.first(a["sel"])).to_have_text(a["text"], use_inner_text=True)
        if op == "expect":
            target = self.expect(self.first(a["sel"]))
            return {
                "visible": target.to_be_visible, "hidden": target.to_be_hidden,
                "enabled": target.to_be_enabled, "disabled": target.to_be_disabled,
                "checked": target.to_be_checked, "unchecked": target.not_to_be_checked,
            }[a["state"]]()
        if op == "hold":
            return self.hold(a["regex"])
        if op == "release":
            return self.release(a["regex"])
        if op == "blocked":
            return list(self.blocked)
        if op == "download":
            with page.expect_download() as info:
                page.click(a["sel"])
            with open(info.value.path(), "rb") as saved:
                return {"name": info.value.suggested_filename, "data": base64.b64encode(saved.read()).decode("ascii")}
        if op == "viewport":
            return page.set_viewport_size({"width": a["width"], "height": a["height"]})
        if op == "reduced_motion":
            return page.emulate_media(reduced_motion="reduce" if a["on"] else "no-preference")
        raise ValueError(f"unknown command '{op}'")


def answer(body: dict) -> None:
    sys.stdout.write(json.dumps(body) + "\n")
    sys.stdout.flush()


def start_browser(playwright):
    try:
        return playwright.chromium.launch(channel="chrome", headless=True)
    except Exception:  # noqa: BLE001 - no Google Chrome: try Playwright's own Chromium
        return playwright.chromium.launch(headless=True)


def main() -> None:
    try:
        from playwright.sync_api import expect, sync_playwright

        playwright = sync_playwright().start()
        browser = start_browser(playwright)
    except Exception as exc:  # noqa: BLE001 - reported to the fixture, which fails the test
        answer({"ok": False, "error": f"no-browser: {exc}"})
        return
    expect.set_options(timeout=TIMEOUT_MS)
    answer({"ok": True, "result": "ready"})
    tabs: dict[int, Tab] = {}
    for line in sys.stdin:
        command = json.loads(line)
        op, tab_id, args = command["op"], command.get("tab"), command.get("args", {})
        try:
            if op == "open":
                tab_id = len(tabs) + 1
                tabs[tab_id] = Tab(browser, expect)
                for regex in args.get("hold", []):
                    tabs[tab_id].hold(regex)
                tabs[tab_id].run("goto", args)
                result = tab_id
            elif op == "close":
                tabs.pop(tab_id).context.close()
                result = None
            else:
                result = tabs[tab_id].run(op, args)
            answer({"ok": True, "result": result})
        except Exception as exc:  # noqa: BLE001 - every failure travels back as the test's failure
            errors = tabs[tab_id].errors if tab_id in tabs else []
            note = f" | page errors: {errors}" if errors else ""
            answer({"ok": False, "error": f"{op} {json.dumps(args)[:300]}: {type(exc).__name__}: {exc}{note}"})
    browser.close()
    playwright.stop()


if __name__ == "__main__":
    main()
