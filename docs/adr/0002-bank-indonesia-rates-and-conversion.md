# 0002. Bank Indonesia Sell rates through a cached browser reader, converted as floats

## Status
accepted 2026-12-10

## Context
The claim converts every receipt to SGD at a rate an auditor can look up: the highest daily rate in Bank Indonesia's Kurs Transaksi Sell column for the claim month. Bank Indonesia publishes no API, and its page refuses headless and bundled-Chromium connections. Ticket RCP-2 (story RCPAS-2) fixes the constants, signatures, error texts and HTTP shape. The later page (RCPAS-3) and Excel writer (RCPAS-4) depend on them. The repository predates the code standard (`docs/conventions/code-standard.md`, mode `report`). It is a flat `app/` with no `contracts/`, no logging setup, and FastAPI `{"detail": ...}` errors.

## Decision
1. Two flat modules in `app/`, following the pattern of `vision.py` rather than the standard's module tree:
   - `bi_rates.py`: the rate source, the caches and the rate rule.
   - `convert.py`: the claim month, the conversion and the rate table value.
   - `convert` and `main` depend on `bi_rates`. `bi_rates` depends on no app module.
2. A new external dependency: Playwright for Python, pinned in `app/requirements.txt`. It drives the installed Google Chrome with a visible window (`channel="chrome"`). It is imported lazily inside `bi_rates.fetch_daily_sell_rates`, so the app, its imports and the tests need neither the package nor a browser.
3. A new data store, a two-level cache:
   - Memory, keyed `daily:<CODE>:<YYYY-MM>` for closed months and `daily:<CODE>:<YYYY-MM>@<ISO date>` for the running month.
   - Disk, for closed months only: the committed JSON file `app/.bi_daily_cache.json`, shaped `{"<CODE>:<YYYY-MM>": {"<YYYY-MM-DD>": rate}}` and written with `indent=2, sort_keys=True`. Its path is `bi_rates.CACHE_PATH`.
4. The clock is read in one place, `bi_rates.today()`, and tests replace it. `convert` reads no clock: year and month arrive as arguments.
5. Rates and amounts are unrounded Python floats. This departs from the standard's rule that money uses a decimal type, for three reasons: the ticket fixes the return type as `-> float`, the criteria compare float literals and relative tolerances, and `/api/rates` sends JSON numbers. Rounding belongs to the claim file (RCPAS-4).
6. Errors:
   - `bi_rates.UnsupportedCurrency(ValueError)` is the typed error for a currency Bank Indonesia does not quote, such as INR.
   - Failures to read the source keep the ticket's `RuntimeError` texts, and Playwright's own errors pass through unchanged.
   - `GET /api/rates` maps errors to a FastAPI `HTTPException` with a string `detail` (422 and 502), not to `application/problem+json`.
   - The route lives at `/api/rates`, not `/api/v1/rates`. This matches the existing routes, and the RCPAS-3 page reads `detail`.
7. This story adds no structured logging and no `contracts/` entry. The app has neither yet, and the 502 `detail` tells the user the cause.

## Consequences
- Bank Indonesia's page is read once per machine for a closed month, which is then served from the file. The running month is read again on the first lookup of each day.
- A live lookup opens a visible Chrome window on the user's machine and takes seconds. The scraper cannot run in a container or in CI, which is out of scope.
- If Bank Indonesia changes its page, the fetch fails with the ticket's "page structure may have changed" error rather than returning a wrong rate.
- The running app may add months to the tracked cache file. Commit them only on purpose.
- A later move to `Decimal`, problem+json or `/api/v1` changes what RCPAS-3 and RCPAS-4 consume, and needs its own ADR.
- The ADR index `docs/adr/README.md` arrives with PR #8 (RCPAS-1), together with `docs/adr/0001-template-lists-and-pdf-rendering.md`. Once both PRs are on `pilot/andri`, the index gets a row for 0002.
