# Expense claim extraction

A pilot exercise: rebuild a receipt-to-expense-claim web app, ticket by ticket, on top of this working skeleton.

The finished app takes a month of receipt photos, reads each one with Gemini, converts every amount to SGD at Bank Indonesia's rate, lets the user check each row, and downloads one Excel claim file with every receipt image embedded.

## What the skeleton does today

- Runs on http://127.0.0.1:8000/ with one command.
- Shows the claim screen (RCP-3): a claim header, a review table that flags receipts needing a look, and a rate slip with the Bank Indonesia rates and the total in SGD. Download builds the Excel claim file with every receipt's picture (RCP-4).
- Sends each image to Gemini (`gemini-3.5-flash`) and shows vendor, date, currency, amount and remarks.
- Ships 21 passing tests, a blank claim template and five synthetic sample receipts.

Everything else is in the tickets.

## Quick start

Needs Python 3.11 or newer and `make`.

```bash
make setup          # creates app/.venv, installs packages, copies app/.env.example to app/.env
# put your Gemini API key in app/.env (next section)
make check-gemini   # sends one sample receipt to Gemini and prints the fields
make run            # http://127.0.0.1:8000/
make test           # every test, no network; the page tests drive headless Google Chrome on 127.0.0.1
```

Then open the page and choose a file from `samples/`.

## Gemini API key

The app calls Gemini over Google's public endpoint with an API key.

1. Open the Google Cloud console in project `agentic-practice-e3fd`.
2. Enable the "Generative Language API" (APIs & Services, Library).
3. Create a key: APIs & Services, Credentials, Create credentials, API key. Restrict it to the Generative Language API.
4. Put it in `app/.env`:

```
GEMINI_API_KEY=<your key>
GEMINI_MODEL=gemini-3.5-flash
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
```

`app/.env` is git-ignored. Keep the key out of commits, issues and chat. The page header shows "Gemini ready" once the key is set, and `make check-gemini` proves the key, the model name and the endpoint with one live call.

## Layout

| Path | What it holds |
|---|---|
| `app/main.py` | FastAPI app: `GET /`, `GET /api/health`, `GET /api/categories`, `GET /api/countries`, `GET /api/chargeable-options`, `GET /api/lists`, `POST /api/extract`, `GET /api/receipts/{id}/image`, `POST /api/claims`, `POST /api/claim` |
| `app/vision.py` | the Gemini call and the parser for its answer |
| `app/lists.py` | the template's dropdown lists: fixed categories, countries, Chargeable options and office currencies, plus clients, projects and Validated by read from the template |
| `app/pdf_pages.py` | renders the first 3 pages of a PDF receipt as images with pypdfium2 |
| `app/xlsx_writer.py` | writes the claim file: a copy of the template with the header, the rate table, one row per receipt on Expenses and Expenses_for_Glints, and each receipt's picture on the Receipt sheet; see ADR 0004 |
| `app/outputs/` | the claim files the app built, one per download name; git-ignored and never cleaned |
| `app/static/index.html` | the page |
| `app/tests/` | pytest suite; the Gemini call is stubbed and any network call fails the test |
| `app/tests/page/` | page tests: pytest serves the app on 127.0.0.1 with Gemini and Bank Indonesia stubbed and drives headless Google Chrome (or Playwright's Chromium: `app/.venv/bin/python3 -m playwright install chromium`); see ADR 0003 |
| `template/expense-claim-template.xlsx` | blank claim form: sheets Expenses, Expenses_for_Glints, Receipt, Lists |
| `samples/` | five synthetic receipts (MYR, IDR, USD, SGD; one as JPEG) |
| `app/.bi_daily_cache.json` | Bank Indonesia daily Sell rates for September and October 2026 (MYR, SGD, USD; VND for October), the fixture for the rate tickets |
| `tools/` | `make_template.py`, `make_sample_receipts.py`, `check_gemini.py` |
| `docs/tickets/` | the 5 tickets of the rebuild, also filed as GitHub issues |

## Tickets

Each ticket is one part of the finished app with its behaviour and numbered acceptance criteria. Work them in dependency order.

| Ticket | Covers | Depends on |
|---|---|---|
| [RCP-1](docs/tickets/RCP-1-receipt-reading.md) | template lists, full extraction rules, PDF receipts | skeleton |
| [RCP-2](docs/tickets/RCP-2-rates-and-conversion.md) | Bank Indonesia daily Sell rates with cache, claim month, cross-rate to SGD | skeleton |
| [RCP-3](docs/tickets/RCP-3-claim-screen.md) | claim header form, review table, flags, rate slip | RCP-1, RCP-2 |
| [RCP-4](docs/tickets/RCP-4-excel-claim-file.md) | Excel writer, Receipt tab with images, batch download | RCP-1, RCP-2, RCP-3 |
| [RCP-5](docs/tickets/RCP-5-visual-finish.md) | the till-slip design | RCP-3, RCP-4 |

RCP-1 and RCP-2 can run side by side. The same tickets are filed as GitHub issues.

## Rules for the exercise

- Every ticket lands through a pull request with its tests.
- `make test` stays green and offline: tests never call Gemini or Bank Indonesia.
- Receipts, names and client data in this repo are synthetic. Add only synthetic data.
- The template in `template/` is read-only for the app; claim files are new copies.
