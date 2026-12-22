# PDF fields in the document workspace

22 December 2026 · [Plan](TASK-PLAN.md) · [Planning notes](TASK-PLANNING-NOTES.md)

## Decisions

- **Placement and state.** The [workspace](../web/frontend/src/features/workspace/page.tsx)
  keeps Agent and OCR in the right pane. A per-document
  [viewer](../web/frontend/src/components/collection-viewer/collection-viewer.tsx)
  owns the PDF edit session. Its React key changes only with the document.
  Selecting another tab or collapsing HTML leaves the viewer mounted.
  A reserved `pdf-edit` tag cannot open the generic editor via a query
  parameter or a registered tab.
- **Editing.** The [HTML pane](../web/frontend/src/features/workspace/components/pdf-fields.tsx)
  shows one page at a time. The same page number drives the image and the HTML.
  Each occurrence gets a labelled input. The [edit hook](../web/frontend/src/features/workspace/hooks/use-pdf-edits.ts)
  supplies one value per exact name and owns acceptance, recovery and download.
  Blur and tab switches have no PDF approval handler. Inputs stay unavailable
  until the layout and accepted review have loaded. Scans and older renditions
  retain the image viewer.
- **Displaying accepted values.** The [overlay code](../web/frontend/src/components/collection-viewer/pdf-overlay.ts)
  shares page coordinates with the HTML text. The [existing overlay lifecycle](../web/frontend/src/components/collection-viewer/use-extraction-highlights.ts)
  redraws saved text under the OCR highlights whenever it clears the viewer.
  The text layer ignores pointer events. PNG fallback keeps the text visible
  and drawing disabled. A collection with missing DZI sources can misalign
  pages, so the [viewer](../web/frontend/src/components/collection-viewer/use-osd-viewer.ts)
  requests PNGs if only part of the collection opens.

## Assumptions and tradeoffs

The worker supplies positions in rendered pixels measured from the top left
after cropping. Each run rotates clockwise about its center. The HTML pane
uses the first field as its text-size reference and scrolls on large pages.
Keeping the image scale during resizing lets a reviewer close HTML without
losing their place. Fitting the page reserves room for the navigator.

The first headed walkthrough showed two issues. With drawing enabled, the
Fit button could overflow the left pane. The [toolbar](../web/frontend/src/components/collection-viewer/viewer-toolbar.tsx)
now shortens the visible context labels at narrow widths and keeps their full
accessible names. On a tall rotated page the first input fit in the HTML pane
while its label was below the fold. Each new HTML page now centers its first
field when the sheet exceeds the pane. This adjusts the local scroll position
without moving focus or touching the image viewport.

The preview assumes a white background and horizontal text before whole-page
rotation. A small margin covers underscores without hiding adjacent punctuation.
Very long accepted values compress to fit the original box. The HTML input
preserves the full text. Native PDF export verifies the result separately.

## Verification

From `web/frontend`, `npm run types:check` passed. An early run was missing the
edit hook while it was under development. The first compact toolbar also
failed five existing accessibility checks because splitting the text changed
its computed name. After adding explicit accessible names,
`npm run test:run -- src/components/collection-viewer src/features/workspace`
passed all 152 tests across 13 files. ESLint and Prettier checks passed on
the modified workspace and viewer files. No tests were edited.

### M3 · Alignment in both image modes

Passed on `index-BNWbf2v_.js` in headed Chrome 159.0.8154.113 at 1600 × 1000.
The [M3 walkthrough](TASK-ACCEPTANCE.md#m3--alignment-in-both-image-modes-requirements-2-45-adr-002003)
used fresh signed-in contexts. I uploaded `form.pdf` (document 4049, review
28) and `placement.pdf` (document 4524, review 35) and accepted `Ada` once
per document.

| Browser condition | Observed image requests | Box drawing in Mineru OCR |
| --- | --- | --- |
| DZI available | Tiles for all 10 pages | Enabled |
| DZI lists returned `[]` | PNGs for all 10 pages | Unavailable |
| 10 DZI descriptors returned HTTP 503 | PNGs for all 10 pages | Unavailable |

I compared the accessibility snapshots and screenshots for 30 page views.
Each run showed all three occurrences on the form and one on each of the
eight placement pages, including cropped pages at 180° and 270°. No stray
underscores, covered punctuation, clipped values, duplicates or displaced
text were visible. Across 33 occurrences, the largest difference between
a rendered center and the worker's coordinates was 0.015 CSS pixels per
axis. This measures the browser's positioning. Visual inspection checked
the result against the underlying page.

After two zoom steps and a pan on page 2, collapsing and reopening HTML
preserved the zoom and moved the viewport by at most 0.12 CSS pixels.
Page 2 stayed selected through an 88-pixel split resize and Fit to page.
The first field and its label remained visible without taking focus.
No browser page errors were recorded.

The local Playwright walkthrough ran from the repository root with
`uv run --isolated --no-project --no-env-file --with-requirements acceptance/pdf_edit/requirements.txt python -u .cache/implementation/m3.py`.
Local evidence under `.cache/implementation/evidence/` includes
`M3-alignment.json`, `M3.log`, `M3-form-dzi-p1-view.png`,
`M3-placement-png-p8-view.png` and `M3-placement-failed-p8-view.png`.
Each page has a corresponding accessibility snapshot ending in `.txt`.
