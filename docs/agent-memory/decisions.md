---
type: memory
topic: decisions
updated: 2026-12-10
sources: [RCPAS-2]
---
# Decisions

- Number type for rates and converted amounts in `app/bi_rates.py` and `app/convert.py`: unrounded floats, not the code standard's decimal type (docs/adr/0002-bank-indonesia-rates-and-conversion.md). Unreviewed: follow it, and flag it again. Assumed in RCPAS-2.
- Automated test for the Playwright page fetch `bi_rates.fetch_daily_sell_rates`: none; tests stub the fetch and the PR asks the user for one manual check with `make run` (docs/adr/0002-bank-indonesia-rates-and-conversion.md). Unreviewed: follow it, and flag it again. Assumed in RCPAS-2.
