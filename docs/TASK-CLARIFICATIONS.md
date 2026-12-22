# In-place PDF editing · architecture decision log

[Assignment](TASK.md#L6-L15) · [Architecture map](TASK-ARCHITECTURE.md) · [Baseline checks](TASK-BASELINE.md)

**22 December 2026** · Reviewed against [`main` at `76b1996`](https://github.com/epam/badgerdoc/commit/76b1996ba446b0e75cb422a51b75e8979236a428).

**Questions for the team**

1. **PDF output (ADR-001).** Is showing saved values in the workspace enough,
   or should users also be able to download a filled PDF? If a download is
   required, should the original remain available separately?
2. **Repeated placeholders (ADR-006).** If `#customer_name` appears several
   times, should editing one occurrence update all of them across the document,
   just those on the same page, or only the edited occurrence?
3. **Extraction ownership (ADR-007).** Should placeholder edits belong to the
   active extraction or to a separate PDF editing extraction? If a reviewer
   starts on Agent or before OCR has run, where should those edits be saved
   and reopened?

**Status on 22 December 2026.** The questions above are still with the team.
We implemented the [agreed plan](TASK-PLAN.md) using the decisions below.
Revisit ADR-001, ADR-006 and ADR-007 if the team's answers differ. See the
[planning history](TASK-PLANNING-NOTES.md) and [implementation report](TASK-IMPLEMENTATION.md).

## ADR-001 · Scope of the edited PDF

**Decision.** Keep Download original unchanged. Offer a separate filled PDF
only after explicit acceptance and while there are no pending PDF changes.
An image overlay alone cannot preserve selectable text or remove old matches
from search. We also need the native page structure, vectors, links and form.

The [writer trial](TASK-WORKER-WRITER.md#what-the-first-experiment-changed)
left two exact matches intact and modified a longer name. We chose pypdf
7.4.2 to clone the source and rewrite text operands at verified positions.
pdfminer.six 20260107 reads the original and the serialized result. Verify
each occurrence, nearby text and fit before sending any bytes. Generate in
memory on demand. Leave accepted values intact on failure, explain the page
and field when known and allow retry without another acceptance.

This version assumes direct horizontal page text in supported fonts. It
rejects ambiguous positions, missing glyphs and values that do not fit.
Font substitution, reflow and shared form XObjects need separate work.

## ADR-002 · Place HTML in the document viewer

**Decision.** Show [one HTML page](../web/frontend/src/features/workspace/components/pdf-fields.tsx)
alongside its image on the left. Keep Agent and the OCR editor mounted on
the right. Closing HTML leaves the current page, zoom, pan, text selection
and pending reviews intact. A separate generic extraction tab would change
the active OCR workflow and risk accepting pending editor text on unmount.

Show accepted values in both DZI and PNG. Keep the [preview layer](../web/frontend/src/components/collection-viewer/pdf-overlay.ts)
below OCR highlights and allow pointer events to reach the viewer. PNG box
drawing stays disabled. The preview assumes a white background and scales
long values to the original bounds. HTML retains the full editable value.

## ADR-003 · Choose the PDF-to-HTML converter

**Decision.** Use the [existing pdfplumber dependency](../workflows/badgerdoc_convert/pyproject.toml)
for newly converted PDFs with selectable text. The [layout helper](../workflows/badgerdoc_convert/badgerdoc_convert/pdf_layout.py)
runs `Page.search()` on each open page. One pass identifies words, spaces,
lines, fields and punctuation. Correct the reading directions and transform
crop margins for page rotations of 0°, 90°, 180° and 270°. The worker sends
`metadata.pdf_layout` with the PNG through the existing Django API. The
browser builds HTML from these positions in the rendered image coordinates.

Require a successful result for every distinct page from 1 through
`total_pages`, including pages with zero matches, and at least one field.
Refresh incomplete layouts. A missing or failed page keeps editing locked.
An image can still be displayed if text extraction fails.

### Decision history

1. **Browser candidate.** PDF.js could handle existing files without
   regenerating renditions. It adds a browser dependency, requires
   [access to the original PDF](TASK-BASELINE.md#L18-L24) and still needs
   logic to match fields across text items.
2. **Existing libraries.** In the [two-page experiment](TASK-ARCHITECTURE.md#adr-003-converter-checks),
   pdfminer.six hOCR dropped a letter at a font change. pdfplumber found all
   three occurrences and excluded adjacent punctuation. The HTML prototype
   used those positions to create three editable inputs.
3. **Performance and alignment.** The [larger comparison](TASK-ARCHITECTURE.md#accuracy-and-performance)
   favoured pypdfium2 for speed and agreement with the PNG. This made it
   the preferred long-term option. Direct use requires mapping text offsets
   to native character indices and managing native resources.
4. **Assignment choice.** All four methods recovered the 240 expected fields
   on simple forms. For this time box, pdfplumber's smaller worker change
   leaves more time for editing, saving and viewer integration. We accept
   slower processing on dense pages and less precise field edges.

**Future recommendation.** Move text and field positioning to pypdfium2 if
conversion time becomes a bottleneck or replacement text leaves original
glyphs visible. It is [already installed transitively](../workflows/badgerdoc_convert/uv.lock#L714-L720).
Declare it directly when adopting it, review [worker isolation](TASK-ARCHITECTURE.md#dependency-trust)
and repeat the placement checks using the existing PNG dimensions.

### Follow-up PRs

- **Older selectable PDFs.** Compute only missing positions from the original
  and stored PNG dimensions. Verify page numbers, rotation and crop against
  the existing images. Use an idempotent worker callback through Django to
  add the layout metadata. Keep the original, rendition IDs, tiles and
  extractions intact. The [full converter](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py)
  deletes prior renditions, so opening the document must never trigger it.
- **Scans.** Use OCR text and word bounds. Verify uncertain names and map
  boxes to the same image coordinates before enabling editing. Reuse shared
  values and acceptance. Image-only pages lack native text operands, so
  searchable export needs its own design and fidelity checks.

## ADR-004 · Save field values through the extraction draft

**Decision.** Use a PDF draft independent of unsaved OCR HTML. Both editors
write whole pages. Combining them could overwrite a pending edit. Keep
changed values in session storage per user and document. Blur, reload,
closing HTML and switching tabs never approve a draft.

On **Accept PDF edits**, [write a complete review](../web/frontend/src/features/workspace/hooks/use-pdf-edits.ts)
with a page for every source page, carrying forward unchanged values.
Store hOCR with stable line block IDs, normalized bounds, surrounding text
and a `data-pdf-field` attribute for the original token. Django [validates
the page set and repeated values](../web/badgerdoc/pdf_review.py) before
completion and again on export. A failed page write leaves the previous
completed review visible. Retry reconciles persisted rows. Revert and
document changes detach the unfinished ID so stale pages cannot reappear.

## ADR-005 · Allow editing before OCR runs

**Decision.** Read embedded text during automatic image conversion. The
first edit opens a `Started` extraction with the dedicated tag, even on
Agent with no OCR results. A viewer visit alone creates no extraction.
Manual OCR keeps its existing lifecycle. Scans and older renditions retain
navigation, zoom and Download original until their follow-up work.

## ADR-006 · Repeated placeholders and shared values

**Decision.** Recognize `#[A-Za-z_][A-Za-z0-9_]*` and share one value for
every exact, case-sensitive name across the document. Each occurrence has
its own labelled input and original position. Editing the second
`#customer_name` changes the first and the one on the next page.
`#customer_name_full` and punctuation remain independent. Apply this rule
to drafts, acceptance, revert, both image modes and export. The earlier
[alternatives](TASK-ARCHITECTURE.md#first-experiment--edit-one-repeated-placeholder)
included independent occurrences and page-local sharing.

## ADR-007 · Choose which extraction tag owns PDF edits

**Decision.** Use `pdf-edit` as the sole storage tag. A selected OCR tag
would mix PDF values with engine output, and Agent can have no active tag.
Other manual edits already use `user-input`. Registering a new workflow tab
would add a second editor. Reserve the tag in the workspace and keep it out
of OCR tabs and chat workflow selection.

Select the latest completed PDF review the user can read, ordered by
`updated_at` then ID descending. Load [every batch of 20 rows](../web/frontend/src/shared/api/adapters/real/extractions.ts)
for that ID. Display only a complete result. The [download endpoint](../web/badgerdoc/views/filled_pdf.py)
checks access to both the source and that completed review on the same
document. Using the displayed ID keeps an open session coherent even when
another reviewer accepts a newer version during pagination.
