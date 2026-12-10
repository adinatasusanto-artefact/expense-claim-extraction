# 0001. Template lists and PDF pages as flat app modules, PDFs rendered with pypdfium2

Status: accepted 2026-12-10

Context:
The claim form accepts only the values of its own dropdowns. Extraction (RCPAS-1), the claim screen (RCPAS-3) and the Excel writer (RCPAS-4) must all check against one copy of those lists. Some lists are fixed in the form: 29 categories, 15 countries of booking and 3 Chargeable options. Clients, projects and the Validated by name live in `template/expense-claim-template.xlsx`, which the app must never write. Airlines, hotels and software vendors send receipts as PDF, but Gemini reads images. The app is a flat FastAPI package in `app/` (`main.py`, `vision.py`) that predates `docs/conventions/code-standard.md`. The standard runs in `report` mode and keeps the existing layout.

Decision:
1. Two modules sit beside `main.py` and `vision.py`. `app/lists.py` is the only source of the template lists: fixed constants, plus clients, projects and `validated_by`, read once per process from the template with openpyxl in read-only mode. `app/pdf_pages.py` turns PDF bytes into page images. No `modules/` tree is introduced.
2. Imports go one way. `main` imports `vision`, `lists` and `pdf_pages`. `vision` imports `lists`. `lists` and `pdf_pages` import no app module. Server code reaches the lists by importing `lists`. The page reaches them through `GET /api/categories`, `GET /api/countries`, `GET /api/chargeable-options` and `GET /api/lists`.
3. A PDF upload is recognised by its content: `%PDF-` within the first 1024 bytes. File name and content type play no part. pypdfium2 renders pages 1 to 3 at scale 2.0 (144 dpi) as RGB images. Gemini receives one PNG per page. The app stores one stacked PNG as `app/uploads/<receipt_id>.png` and never writes the PDF, so every later reader of `app/uploads/` sees an image.
4. `pypdfium2` is pinned to one exact version in `app/requirements.txt`.
Rejected: PyMuPDF, because its AGPL-3.0 licence would bind the app.
Rejected: pdf2image, because it needs Poppler installed on every machine.

Consequences:
- One list definition serves the prompt, the parser, the page and the Excel writer. A change to the template's clients or projects shows after the app restarts.
- PDF support needs no system package, because pypdfium2 ships PDFium inside its wheels under permissive licences. The wheels add several megabytes of native code to `app/.venv`.
- PDFium is not thread-safe, so rendering must stay on one thread. Today the `async def` extract handler runs it on the event-loop thread. Moving rendering to a worker pool requires a lock in `pdf_pages`.
- Pages after the third are never read. For a PDF receipt, the stored PNG is the only copy the app keeps.
- Moving the app to the standard's `modules/` layout is a separate story.
