---
type: memory
topic: file-caches
updated: 2026-12-10
sources: [RCPAS-2]
---
# File caches

- Write a cache file that a FastAPI route updates through a temp file and `os.replace` under a `threading.Lock`, and test two writers. Learned in RCPAS-2.
