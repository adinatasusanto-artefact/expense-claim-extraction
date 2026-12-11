---
type: memory
topic: test-fixtures
updated: 2026-12-10
sources: [RCPAS-4]
---
# Test fixtures

- Patch `main.OUTPUTS_DIR` to a tmp folder in any test that builds a claim, since `app/tests/conftest.py` leaves it real; page tests also pass Pillow PNG bytes to `add_receipts(data=...)`. Learned in RCPAS-4.
