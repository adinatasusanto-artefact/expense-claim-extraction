---
type: memory
topic: untrusted-text
updated: 2026-12-10
sources: [RCPAS-4]
---
# Untrusted text

- When a story writes Gemini, receipt or request text into a file a person opens, list each such cell in the plan's Risks with its injection guard and test. Learned in RCPAS-4.
- Write Gemini, receipt and request text into claim workbook cells only through `xlsx_writer._put`, which saves a string cell, and test that `=1+1` reloads with data type `s`. Learned in RCPAS-4.
