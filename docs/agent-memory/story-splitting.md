---
type: memory
topic: story-splitting
updated: 2026-12-10
sources: [RCPAS-1, RCPAS-4]
---
# Story splitting

- List the new ADR file, `docs/adr/README.md` and `README.md` in `files_expected` when a story has `architecture: true`. Learned in RCPAS-1.
- List a new `app/tests/page/test_<feature>.py` in `files_expected` when a story has `ui: true`, and `app/tests/page/browser_worker.py` when its test needs a new browser command. Learned in RCPAS-4.
