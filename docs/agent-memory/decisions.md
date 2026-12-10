---
type: memory
topic: decisions
updated: 2026-12-10
sources: [RCPAS-2, RCPAS-3, RCPAS-4]
---
# Decisions

- Number type for rates and converted amounts in `app/bi_rates.py` and `app/convert.py`: unrounded floats, not the code standard's decimal type (docs/adr/0002-bank-indonesia-rates-and-conversion.md). Unreviewed: follow it, and flag it again. Assumed in RCPAS-2.
- Automated test for the Playwright page fetch `bi_rates.fetch_daily_sell_rates`: none; tests stub the fetch and the PR asks the user for one manual check with `make run` (docs/adr/0002-bank-indonesia-rates-and-conversion.md). Unreviewed: follow it, and flag it again. Assumed in RCPAS-2.
- Id of the file input in `app/static/index.html`: `files`, as `app/tests/test_main.py::test_page_loads` asserts, not the ticket's `fileInput`; the user chose this at the RCPAS-3 plan gate over editing the test. Unreviewed: follow it, and flag it again. Assumed in RCPAS-3.
- Held-out acceptance test that fails on its own regex while the page tests and the browser check prove the behaviour: the QA write worker corrects that test, the page code stays. Unreviewed: follow it, and flag it again. Assumed in RCPAS-3.
- Page-test files a `ui: true` story needs that its `files_expected` left out (a new `app/tests/page/test_<feature>.py`, a new command in `app/tests/page/browser_worker.py`): add them to `files_expected`, changing no existing command or test. Decided by a person in RCPAS-4.
