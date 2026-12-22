# Conversion worker and placeholder positions

This note records my part of the [implementation plan](TASK-PLAN.md).
The [planning notes](TASK-PLANNING-NOTES.md) describe the earlier choice of
pdfplumber. The baseline was `76b1996`.

## How the design changed

I first tried default word extraction against the rotated pages in
`placement.pdf`. The words at 180° and 270° came out backwards. Correcting
character order alone still put consecutive words on separate lines on
sideways pages. The [layout helper](../workflows/badgerdoc_convert/badgerdoc_convert/pdf_layout.py)
sets the reading directions for both lines and characters, then asks
pdfplumber for logical text order. The same search returns the token, its
original bounds, adjacent punctuation and the whitespace used to reconstruct
each line. This keeps the two names in one PDF instruction separate and
joins the name that changes font halfway through.

The [PDF activity](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py)
uses the page already open for image rendering. It publishes the layout with
the PNG through the existing Django upload API. There is no separate write
that might arrive before the image it describes. The tradeoff is that a
rendition response grows with the number of words. The activity releases
each page’s parsed text after extraction.

## What readers can rely on

- Every new PDF rendition has an independent `metadata.pdf_layout`. Its
  `width` and `height` match the actual PNG pixels. `rotation` is clockwise
  in degrees. Each word has `text`, a one-based `line` and a `bbox` with
  left, top, right and bottom coordinates from the top left of the PNG.
  `space: true` inserts one space before the word on that line.
- `field: true` marks an exact, case-sensitive placeholder. Each occurrence
  gets its own bounds. The viewer and writer use the same positions, and
  the reviewer supplies one value per exact name.
- `ready` means the worker processed that page, including a zero-match page
  or a scan with an empty word list. A text error returns `failed` and no
  partial text. PNG and DZI conversion can continue. Editing requires all
  page numbers to be ready and at least one field in the document.
- Existing renditions without a layout retain their old behavior. Future
  backfill should compute positions from the original and the stored PNG
  dimensions. Calling the full converter would delete the existing images.
  Scans need a separate OCR path and recognition checks.

## Assumptions and limits

The worker follows the registry’s PDF extension and the planning assumption
`#[A-Za-z_][A-Za-z0-9_]*`. Large gaps or a line break can split a name.
An overprinted hash triggers character deduplication to avoid paying that
cost for every document. Embedded but invisible text and arbitrary rotations
inside a single page need further evaluation.

The worker maps the visible crop margins through the page rotation and
scales each axis to the rendered dimensions. These are nominal character
bounds. At 750 dpi the underscore on the split-font sample extends 14 pixels
below its box. The viewer needs extra vertical cover and very little extra
width to avoid obscuring punctuation. The [earlier measurements](TASK-ARCHITECTURE.md#accuracy-and-performance)
explain the case for revisiting PDFium if other fonts need closer alignment.

Rendition metadata now contains source text. The conversion and shared HTTP
logs report IDs, actions and status codes, leaving out raw document objects,
request payloads, response bodies, headers and signed file URLs. This reduces
diagnostic detail. Layout failures identify the page and exception type.

## Checks

- Ran `uv run --no-env-file --frozen pytest -q` in
  `workflows/badgerdoc_convert`. The existing test passed. It covers the
  image upload with a generic source, so I also exercised the activity with
  actual PDF bytes and in-memory API callbacks.
- In `workflows/badgerdoc_common`, two storage checks reproduced the
  [baseline bucket conflict](TASK-BASELINE.md#checks-before-implementation).
  With the inherited bucket unset so the tests could choose their own,
  `uv run --no-env-file --frozen env -u BADGERDOC_OBJECT_STORAGE_BUCKET pytest -q`
  passed all 35 cases. The tests were unchanged.
- All 75 pages of the seven generated PDFs produced readable PNGs and
  `ready` layouts. The three readiness pages had one, zero and one fields.
  A forced search exception on page 2 produced `ready`, `failed`, `ready`
  with all three images intact. Local evidence is in
  `.cache/implementation/evidence/worker-layout.log`.
- Measured ink at all five field positions in the form and all eight
  rotation and crop combinations. The planned cover cleared the original
  text without touching the following comma or period. Local measurements
  are in `.cache/implementation/evidence/worker-bounds.log`.
- A separate synthetic page drew two fields twice at the same positions and
  added a third field beyond the visible crop. The layout contained just the
  two visible fields, each once.
- Black and isort checks, mypy with `--check-untyped-defs` and Bandit
  passed on the six changed Python files. Pylint retained two pre-existing
  warnings about the DPI comment and an interpolated pyramid log message.

## M7 · Pagination, overlap and access

I ran the [M7 walkthrough](TASK-ACCEPTANCE.md#m7--pagination-overlap-and-access-requirements-45-adr-004007)
in headed Chrome 159.0.8154.113 against the local candidate serving
`index-BNWbf2v_.js`. I uploaded fresh ledgers through the UI and compared
the actual browser responses with the saved pages and downloaded PDF text.
The local Playwright driver was run from the repository root.

```sh
uv run --isolated --no-env-file --no-project --with-requirements acceptance/pdf_edit/requirements.txt python -u .cache/implementation/m7.py
```

| Document | Review | Records per batch at limit 20 | Final accepted values |
| --- | --- | --- | --- |
| 4086 | 30 | 19 | Ada and R42 |
| 4473 | 33 | 20 | Ada and R42 |
| 5029 | 40 | 20 then 1 | Ada and R42 |
| 5029 | 41 | 20 then 1 | Eva and R99 |

After review 40 returned 20 records, I held the second request while another
session accepted review 41. The reader displayed no editable partial review.
Releasing the request finished review 40. Its HTML, viewer and download used
Ada and R42 throughout. A fresh reader saw review 41. The author of review
40, who lacked permission to see review 41, still opened and downloaded
review 40. I checked every page in all three sessions.

Three temporary nonstaff accounts covered document access, review access
and both grants. The export returned HTTP 404 in all five denial cases.
These were missing document access, missing review access, unfinished
review 52, completed OCR review 53 and review 41 requested against document
4086. Every denied response excluded PDF bytes and private values. Both
authorized controls returned HTTP 200 with the expected text on all 21 pages.
I removed the temporary accounts and their test reviews after the checks.

Local evidence is under `.cache/implementation/evidence/`. The request and
access results are in `M7.log`. Compare `M7-held-last.png`,
`M7-fresh-last.png` and `M7-filtered-last.png` with the matching accessibility
snapshots and PDFs. Some early screenshots caught the overlays before the
background tiles loaded. I reopened the documents and checked the final page
after tile delivery in `M7-19-settled.png`, `M7-20-settled.png` and
`M7-21-fit.png`.
