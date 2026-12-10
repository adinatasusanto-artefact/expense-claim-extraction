# 0003. Page tests drive headless Chrome from a separate process

Status: accepted 2026-12-10

Context:
The claim screen (ticket RCP-3, story RCPAS-3) is one static page, `app/static/index.html`, with inline script. Its 20 acceptance criteria are behaviour in a browser: selects that follow each other, a reading queue, rows that move between groups, a slip that totals converted amounts. A test through `TestClient` sees only the served text and proves none of that. ADR 0002 said the app, its imports and the tests need neither the Playwright package nor a browser, and `app/tests/test_bi_rates.py::test_importing_the_app_loads_no_playwright` holds the import part of it. Playwright for Python is already pinned in `app/requirements.txt` for the Bank Indonesia reader.

Decision:
1. The page is tested in a real browser under `make test`. The tests live in `app/tests/page/`.
2. pytest serves the real FastAPI app on `127.0.0.1`, port 0, from a thread (`uvicorn.Server` on a socket that already listens). The two outside sources are replaced in the pytest process: `vision.extract_receipt_images` (Gemini) and `bi_rates.daily_sell_rates` (Bank Indonesia).
3. The browser runs in a subprocess, `app/tests/page/browser_worker.py`, which speaks JSON lines over its pipes. Only that process imports Playwright. The pytest process never does, so the import test of ADR 0002 holds in any test order.
4. The worker starts the installed Google Chrome headless (`channel="chrome"`) and falls back to Playwright's own Chromium. No new dependency is added.
5. Every request to a host other than `127.0.0.1` is aborted in the browser and recorded. The tests stay offline.
6. Where no browser starts, the page tests fail with an install hint (`app/.venv/bin/python3 -m playwright install chromium`). They are never skipped: a green `make test` means the criteria were proven.
7. Tests wait through the page (a DOM condition, a text, a state). They do not sleep and do not poll in-process state.

This changes one sentence of ADR 0002: the tests of the page now need a browser. The app and its imports still need none, and the tests outside `app/tests/page/` are unchanged.

Consequences:
- `make test` needs Google Chrome or Playwright's Chromium on the machine, and CI would need one of them.
- The page tests add browser time to `make test`: one new browser context per test, a few hundred milliseconds each.
- The page's rules (amount parsing, claim month, formatting) are top-level script functions, so the tests can call them as vectors through the browser. `claimMonth` is checked against `convert.claim_month`.
- A stub is chosen by the uploaded bytes, so a test controls what each file "reads as" while the real `/api/extract` and `/api/rates` routes run.
- The harness is test code only. A later move of the script to its own file or to a JavaScript test runner needs its own ADR.
