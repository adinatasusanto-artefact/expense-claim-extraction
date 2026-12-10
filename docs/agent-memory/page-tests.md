---
type: memory
topic: page-tests
updated: 2026-12-10
sources: [RCPAS-3]
---
# Page tests

- Assert a control's attributes on the live DOM through the `page` fixture, never by a regex on the source of `app/static/index.html`, which builds its controls in script. Learned in RCPAS-3.
