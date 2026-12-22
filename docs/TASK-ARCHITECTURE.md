# In-place PDF editing · architecture map

Scope is [TASK.md, requirements 1–6](TASK.md#L6-L15). The comparison base is
`main` at `76b1996`, also the feature branch HEAD at review time.
This assessment covers the source, tests, sample documents and isolated
converter experiments. The workspace integration has not been tested.

**The workspace has an obvious integration point. Placeholder identity is the
open design problem.** BadgerDoc has three representations of a document.
The original PDF supplies the source, image renditions supply the pixels, and
tagged hOCR pages hold editable text. A page number connects them. Nothing
currently identifies the same occurrence of `#some_text` across all three.

## What exists and what the task adds

Solid arrows show current data flow. Dashed arrows show proposed additions.

```mermaid
flowchart TD
    PDF["Original PDF · Document.file"] --> PNG["PNG renditions"]
    PNG --> DZI["DZI tiles"]
    PNG -->|fallback| Viewer["CollectionViewer · OpenSeadragon"]
    DZI --> Viewer
    PDF -.->|pdfplumber · words and field bounds| HTML["React HTML view · positioned text and inputs"]
    HTML -.->|edit an existing block| Editor["ExtractionEditor · Tiptap"]
    HTML -.->|first block on an empty page| State["useExtractionState"]
    OCR["OCR workflows"] -->|Django API| Pages["ExtractionPage · hOCR"]
    Pages -->|latest completed pages by document and tag| State
    State -->|scoped pages| Editor
    Editor -->|editor HTML| State
    State -->|changed pages| Save["useExtractionApi"]
    Save -->|Django API| Pages
    State -->|block rectangles| Viewer
    State -->|page and block context| Chat["Agent and extraction chat"]
    State -.->|field values and anchors| HTML
    State -.->|saved text at field bounds| Viewer
```

## Component coupling

The ratings estimate how easily a change for this task could affect another
workspace feature. They assume the worker extracts text and React renders HTML.

| Component | Coupling | What a change can affect |
|---|---|---|
| `useExtractionState` | Very high | Combines text and block edits into the save payload. Also controls dirty state, selection, highlights and revert. |
| `ExtractionEditor` | Very high | Tiptap owns the live document. Its serialization and focus lifecycle determine which edits are saved or accepted. |
| `WorkspacePage` | High | Connects routes, active tag, page, editor, viewer and chat. A view change can accidentally switch the extraction. |
| `CollectionViewer` | High | Shares page and block selection with the editor. Owns the viewport, image fallback and overlay lifecycle. |
| `useExtractionApi` | High | Coordinates draft writes, completion and the refresh that makes accepted values visible. |
| Django `ExtractionPage` | Medium | Existing page storage may suffice if field identity survives hOCR validation and editor serialization. |
| Agent and extraction chat | Indirect | Context links depend on stable block IDs and the correct extraction ID for each page. |
| Conversion workflows | Medium | The worker would supply page layout alongside PNGs. A text extraction failure must leave image conversion working. Existing renditions need layout generated separately. |

## Rendering and placement · requirements 1–2

| Component | Responsibility and dependency |
|---|---|
| [WorkspacePage](../web/frontend/src/features/workspace/page.tsx#L43-L109) | Both task and document routes resolve a document ID here. The URL's `tag` selects an extraction. Agent is the default and has no active extraction query. |
| [SplitView](../web/frontend/src/features/workspace/page.tsx#L540-L576) | The left pane hosts the viewer. The right pane hosts Agent or extraction results. Put the HTML view in the left pane alongside the viewer. Making HTML a right-hand tag would change which data loads and [reset pending edits](../web/frontend/src/features/workspace/hooks/extraction-state/use-extraction-state.ts#L117-L137). |
| [Original file](../web/frontend/src/shared/api/badgerdoc/transformers.ts#L82-L112) | The workspace already has `document.pdfUrl`. [Download original](../web/frontend/src/components/collection-viewer/collection-viewer.tsx#L143-L178) fetches it. A browser converter could use the same source. Verify access with a real PDF. |
| [Conversion worker](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L49-L89) | The worker uses pdfplumber to rasterize pages and uploads PNG children with page and size metadata. [Registry fixtures](../web/badgerdoc/fixtures/workflowregistry.json#L9-L57) configure automatic PDF → PNG → DZI and manual MinerU OCR. A visible document can have no extraction. |
| [Document adapter](../web/frontend/src/shared/api/adapters/real/documents.ts#L96-L109) | Requests DZI first, then PNG. [CollectionViewer](../web/frontend/src/components/collection-viewer/collection-viewer.tsx#L55-L122) also falls back on load failure. The [page source type](../web/frontend/src/shared/api/badgerdoc/types.ts#L88-L92) only describes images and tiles. Keep the HTML renderer separate. |

### Is there an existing PDF-to-HTML converter?

BadgerDoc's [conversion workflows](../workflows/badgerdoc_convert/badgerdoc_convert/converters.py#L22-L59)
produce PNG and DZI. Those are two sources for the same viewer, with PNG as
fallback. They establish where HTML belongs but provide no precedent for a
switch versus two simultaneous views.

[ADR-003](TASK-CLARIFICATIONS.md#adr-003--choose-the-pdf-to-html-converter) selects
[pdfplumber](../workflows/badgerdoc_convert/pyproject.toml#L7-L13) for positioned text.
The [worker already opens each PDF](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L63-L89).
Extract words and field bounds there, relative to the visible page.
React can render text and inputs from this data without injecting PDF-derived
markup. Keep the HTML view separate from the [blocks Tiptap expects](../web/frontend/src/features/workspace/components/extraction-editor/extraction-block-extension.ts#L111-L117).
The [converter checks](#adr-003-converter-checks) cover split text, alignment
and delivery. The choice assumes a positioned text view is sufficient.
The existing image viewer preserves graphics and original typography.

## Editing and persistence · requirements 3–4

For `#customer_name` edited to `Ada`, **the value is `Ada`**. The placeholder
name and position identify where to display it. [Requirement 4](TASK.md#L12-L13)
specifies the extraction as the destination.

An [extraction](../web/badgerdoc/models/extraction.py#L22-L47) records results
for a document. Its pages can contain [ordinary HTML or position-aware hOCR](../web/docs/docs/extraction_formats.md#L3-L15).
OCR is one way to produce those results. The [bundled registry](../web/badgerdoc/fixtures/workflowregistry.json#L1-L134)
automates image conversion and marks OCR workflows as manual. A PDF can be
viewable before any OCR runs.

The existing edit path requires an active tag [to build a payload](../web/frontend/src/features/workspace/hooks/extraction-state/use-extraction-state.ts#L319-L322).
With a tag selected, the [first-block test](../web/frontend/src/features/workspace/hooks/extraction-state/use-extraction-state.test.tsx#L6-L31)
starts from zero extraction pages. The [save hook creates an extraction for user edits](../web/frontend/src/features/workspace/hooks/extraction-api/use-extraction-api.test.tsx#L74-L89).
This gives a precedent for saving without prior OCR. On an empty tab
[Tiptap is absent](../web/frontend/src/features/workspace/components/extraction-results-tab.tsx#L92-L96),
so the first edit must also work without a mounted editor.

1. **Read by document and tag.** [The real adapter](../web/frontend/src/shared/api/adapters/real/extractions.ts#L11-L21) requests `Completed` extractions. [Django](../web/badgerdoc/views/extraction_page.py#L460-L501) picks the newest matching row **per page**. Pages 1 and 2 can belong to different extractions. The response is [paginated at 20 by default](../web/badgerdoc/views/_pagination.py#L9-L18) and the adapter reads only the first result set.
2. **Edit one shared draft.** [Tiptap](../web/frontend/src/features/workspace/components/extraction-editor/extraction-editor.tsx#L123-L169) emits the whole editor document. [The page splitter](../web/frontend/src/features/workspace/helpers/extraction-utils.ts#L34-L70) uses `data-block-id` and `data-page`. Passing only one field's HTML can [mark omitted pages as deleted](../web/frontend/src/features/workspace/hooks/extraction-state/use-extraction-state.ts#L206-L239). When the editor is mounted, route the edit through its current document. Preserve surrounding text, block IDs and geometry.
3. **Merge carefully.** [useExtractionState](../web/frontend/src/features/workspace/hooks/extraction-state/use-extraction-state.ts#L319-L375) builds the payload from structural edits, then overwrites matching pages with pending editor HTML. A parallel field store or a change to only `editedExtractionPages` can lose edits. Likewise `scopedExtractionPages` alone does not include pending typing.
4. **Save and accept are distinct.** [useExtractionApi](../web/frontend/src/features/workspace/hooks/extraction-api/use-extraction-api.ts#L27-L104) creates a `Started` extraction with the active tag and `user-input`, then PATCHes or POSTs changed pages. Accept marks it `Completed` and refreshes the query. [Django checks page writes](../web/badgerdoc/views/extraction_page.py#L68-L151) and [the model](../web/badgerdoc/models/extraction_page.py#L6-L18) stores one text payload per extraction and page. A successful draft write alone will not appear in the completed read.
5. **Display separately.** [The highlight transformer](../web/frontend/src/shared/api/badgerdoc/transformers.ts#L15-L48) reads `block_*` boxes on a 0–1000 scale. Those boxes can cover entire paragraphs. They contain no field text. [The overlay hook](../web/frontend/src/components/collection-viewer/use-extraction-highlights.ts#L128-L199) clears all overlays on redraw. Coordinate read-only value rendering with that lifecycle and [PNG's explicit suppression of highlights](../web/frontend/src/components/collection-viewer/collection-viewer.tsx#L92-L112). Keep PNG box editing disabled.

## Behavior to preserve · requirement 5

| Risk | Existing contract |
|---|---|
| Accidental acceptance | [Editor blur saves and destruction attempts acceptance unless reverting](../web/frontend/src/features/workspace/components/extraction-editor/extraction-editor.tsx#L123-L169). [Reload recovery](../web/frontend/src/features/workspace/page.tsx#L237-L265) also calls acceptance. Keep the editor mounted when changing views. |
| Wrong page or lost zoom | [Page sync](../web/frontend/src/components/collection-viewer/use-current-page-sync.ts#L48-L119) translates one-based page numbers to zero-based viewer items. [Viewer initialization](../web/frontend/src/components/collection-viewer/use-osd-viewer.ts#L36-L75) fits the first page. Keep the viewer mounted and share `currentPage`. |
| Broken helper references | Assuming “helper” means Agent and extraction chat, [block paths](../web/frontend/src/features/workspace/helpers/extraction-chat-context/extraction-chat-context.ts#L189-L203) include document, extraction, page and block ID. [Chat resolves extraction IDs per page](../web/frontend/src/features/workspace/hooks/extraction-chat-context/use-extraction-chat-context.ts#L48-L62). Preserve [dirty and saving guards](../web/frontend/src/features/workspace/components/extraction-results-tab.tsx#L68-L80). |
| Leaking edits across documents | [Tab, queue and hierarchy navigation](../web/frontend/src/features/workspace/page.tsx#L323-L401) can preserve the tag while changing document. Test isolation by document **and** tag. The in-progress extraction ref is cleared on completion, so exercise interrupted saves too. |

## Decisions for the five-hour assignment · requirement 6

**Pending team clarification.** The [decision log](TASK-CLARIFICATIONS.md#L7-L18)
tracks PDF downloads, repeated placeholders and extraction ownership.
For now, display values over DZI and PNG and preserve the original.

| Implementation decision | Proposed starting point |
|---|---|
| Layout | Show HTML and the image together in the left pane for the first demonstration. Preserve the active tag and the right pane. |
| Conversion | Use pdfplumber in the worker and render HTML in React. Verify fields in both viewer modes. For scans, check for usable OCR text. |
| First save | The destination is open under ADR-007. Preserve existing page content and test creating the first block when no extraction pages exist. |
| Field identity | Track each occurrence's position. Whether occurrences share a value is open under ADR-006. Test whether an inline mark survives Tiptap serialization and Django validation. |

## First experiment · edit one repeated placeholder

This is an edge case derived from [“every recognized placeholder”](TASK.md#L10-L11).
The task specifies no propagation between equal names. The three mock hOCR
pages contained no matching fields. The two candidates that pdfplumber found
in the bundled PDFs were chart labels on [sample.pdf](../web/frontend/public/documents/sample.pdf#page=13)
when rendered. These samples establish no rule for linking occurrences.
The isolated input check covered steps 1–2. The workspace flow remains untested.

Use a PDF with `#customer_name` twice on page 1 and once on page 2.
Include unrelated text on both pages to check for accidental changes.

1. Convert both pages to HTML. Verify that all three fields are editable
   and that each has its own bounds.
2. Enter `Ada` in the second field on page 1. Under document-wide sharing,
   all three fields change. Page-wide sharing changes both fields on page 1.
   Independent editing changes only the second field. ADR-006 remains open.
3. Accept and reload from Django. Check that HTML, DZI and PNG agree at
   each position and that unrelated text on both pages is unchanged.
4. Change `Ada` to `Jane` and revert. Verify the prior values at all positions.

The edited occurrence no longer contains `#customer_name` after step 2. A text search
alone cannot recover its identity. If step 3 fails, trace the field through
Tiptap serialization, the saved hOCR and the completed-page response before
expanding the UI.

Extend the [editor](../web/frontend/src/features/workspace/components/extraction-editor/extraction-editor.test.tsx#L59), [state](../web/frontend/src/features/workspace/hooks/extraction-state/use-extraction-state.test.tsx#L6) and [save](../web/frontend/src/features/workspace/hooks/extraction-api/use-extraction-api.test.tsx#L74) tests for mixed edits and revert. Verify reload against [Django](../web/badgerdoc/tests/test_extraction_page.py#L646), since the [mock adapter](../web/frontend/src/shared/api/adapters/mock/extractions.ts#L11-L40) returns fixtures on read. Then exercise zoom, PNG fallback, page 21, [Agent context](../web/frontend/src/features/workspace/page.test.tsx#L421), tag changes and next-task navigation.

## ADR-003 converter checks

The [worker lock](../workflows/badgerdoc_convert/uv.lock#L701-L720) includes
pdfminer.six and [pypdfium2](../workflows/badgerdoc_convert/uv.lock#L923-L924)
through pdfplumber. Only pdfplumber is a direct PDF dependency. The checks
used a frozen worker environment and a separate temporary PDF.js install.
The [decision history](TASK-CLARIFICATIONS.md#decision-history) explains why
pdfplumber was selected for the assignment and pypdfium2 is recommended for
future performance and placement improvements.

### Split text and editable inputs

The initial smoke test preserved two plain `#some_text` occurrences in both
pdfminer.six HTML and hOCR. To test a harder case, the next PDF placed
`To: #customer_name.` and `CC: #customer_name.` on page 1 and repeated the
first line on page 2. The second field switched fonts, and the third used a
PDF text array. The check required separate bounds for each occurrence with
the label and period outside the editable region.

| Tool and documented capability | Result on two pages with three `#customer_name` fields |
| --- | --- |
| [pdfplumber 0.11.9](https://github.com/jsvine/pdfplumber#extracting-text) offers word coordinates and experimental regex search with character boxes. | `Page.search()` returned three distinct boxes, excluding adjacent periods. It handled a single run, a switch to bold after `#cust` and a PDF `TJ` array with three fragments. |
| [pdfminer.six 20251230](https://pdfminersix.readthedocs.io/en/latest/reference/highlevel.html) exposes layout objects and warns about non-text output formats. | `extract_pages()` preserved all three with character bounds. Normal HTML preserved all three across DOM nodes. Exact mode emitted separate character spans. hOCR produced `#custmer_name` at the font switch. None supplied inputs or `ocr_carea` blocks. |
| [pypdfium2 5.6.0](https://pypdfium2.readthedocs.io/en/stable/python_api.html#pypdfium2._helpers.textpage.PdfTextPage) supports literal search and per-character geometry. | Found the known name three times. Discovering arbitrary names still needs pattern matching and mapping string offsets to PDFium character indices, which can differ. |
| [PDF.js 6.5.438](https://mozilla.github.io/pdf.js/examples/) renders a viewport and provides [positioned text items](https://github.com/mozilla/pdf.js/blob/master/src/display/text_layer.js). | In Node, searching each item found two complete fields. Joining items recovered the third but also joined unrelated lines in a negative test. Matching needs line and spacing checks. |

A standalone HTML prototype used pdfplumber text and positions. A DOM check
changed only the second input to `Ada` and verified the other values, labels
and punctuation. Independent inputs were a test condition. ADR-006 is open.

### Accuracy and performance

The larger fixture had 20 pages with six labelled rows per page. Each row
followed `ID: #field_00_0, To: #last_name.` with zero-based page and row
numbers. After `#la`, the suffix alternated between a second text operation,
a switch to bold and a text array. The check compared the ordered list on
each page with the generated names. All four methods recovered all 240
occurrences. PDF.js needed a join that respected line endings. This establishes
recall on simple forms. It says little about false positives in ordinary PDFs.

Median elapsed milliseconds for the whole file, with first-page time in
parentheses. Each method reopened in-memory PDF bytes five times after a
warm-up on macOS arm64. Python 3.13.5 ran the worker libraries locally. The [worker image](../workflows/Dockerfile.base#L1-L3) targets Python 3.12.

| Method | Forms · 20 pages | sample.pdf · 14 pages | output.pdf · 10 pages |
|---|---:|---:|---:|
| pdfplumber · words and `Page.search()` | 46 (5) | 1,537 (57) | 1,297 (125) |
| pdfminer.six · lines and matched characters with `detect_vertical=True` | 26 (2) | 1,086 (27) | 881 (84) |
| pypdfium2 · split text, translate indices and collect character boxes for each token | 6 (1) | 114 (9) | 86 (15) |
| PDF.js · text items and estimated match endpoints in Node 26 | 8 (3) | 82 (10) | 59 (11) |

These are different amounts of work. PDF.js timings exclude browser worker
startup, DOM layout and accurate substring measurement. All exclude network,
HTML display and image generation. Separately, rendering and encoding just
page 1 as PNG took 513 ms on `sample.pdf` and 722 ms on `output.pdf`. The
worker pays the extra extraction cost once per conversion. Browser parsing
can start on demand but each new session needs access to the source.

On the two text-heavy files, cropping and running `dedupe_chars()` on every
page before pdfplumber search took 8.8 and 12.4 seconds. Reserve that cleanup
for suspected overprinting. A single pass over words still misread doubled
glyphs and took 1.8 and 1.4 seconds.

**Alignment.** The test compared each box to the non-white pixels of a single
12 pt Courier field rendered at [750 dpi](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L20-L23).
It covered 0°, 90°, 180° and 270°, each with and without an asymmetric crop.
Default pdfplumber extraction reversed 180° and 270° text. Using its reported
crop origin at 90° shifted the field by 30 pt. With reading direction and the
rotated crop origin corrected, all eight matched. Box edges differed from
ink by up to 18 px (1.7 pt), enough to leave an underscore visible.
PDFium character boxes mapped with [`get_posconv()`](https://pypdfium2.readthedocs.io/en/stable/python_api.html#pypdfium2._helpers.bitmap.PdfBitmap.get_posconv)
were within 2 px on all eight. A separate [`PdfPosConv`](https://pypdfium2.readthedocs.io/en/stable/python_api.html#pypdfium2._helpers.bitmap.PdfPosConv)
check used the existing PNG dimensions without a second render. It passed
the same eight cases and returned distinct positions for all 240 fields.

Across Courier, Helvetica, Helvetica Bold, Times Roman and Times Italic at
8, 12 and 18 pt, the largest edge error was 2 px for PDFium and 27.2 px for
pdfplumber and pdfminer.six. The latter two missed up to 15.7 px of ink in
Courier. The reference PNG uses PDFium itself, so this measures agreement
with BadgerDoc's viewer. PDF.js DOM alignment remains unverified.

**Recognition limits.** The test pattern `#[A-Za-z_][A-Za-z0-9_]*` is an
assumption. With pdfplumber defaults, a 3 pt gap stayed inside the name.
A 4.2 pt gap or a line break after the underscore yielded only `#customer_`.
Restricting to the visible area and deduplicating characters removed an
off-page match and duplicate glyphs. Invisible text still matched. On the
[bundled sample](../web/frontend/public/documents/sample.pdf#page=13), both
remaining matches were chart labels. An image-only copy of the test page
yielded no fields. For `jlumines-2022-244-118689.pdf`, pdfplumber returned
zero pages while PDFium and PDF.js saw ten with no extractable text.
Distinguish a failed page read from a page without placeholders. Reading
PDFium text separately cannot repair a [page loop](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L63-L71)
that never runs. Testing pdfplumber 0.11.11 with pdfminer.six 20260107 and
pypdfium2 5.16.0 reproduced the page count difference.
PDFium, pdfminer.six and PDF.js all split the 3 pt gap. All four picked up
invisible text. The joined PDF.js items yielded three candidates on
`sample.pdf`, versus two from pdfplumber and PDFium and zero from pdfminer
lines. These counts cannot establish precision without labelled examples.

### Implementation cost

Estimates count converter-specific source, fixture and test files. They
exclude manifests, generated locks and work common to all candidates
(viewer switching, editable inputs, stable occurrence IDs, draft edits,
accept/revert and DZI/PNG overlays). These ranges are estimates for planning.

| Candidate | Estimated files | Additional work and dependency cost |
|---|---:|---|
| pdfplumber | 7–10 | Add search to the open page loop, correct crop and reading direction, test overprinting. No dependency change. |
| pdfminer.six | 8–12 | Traverse layout trees, map inserted whitespace to characters and project bounds. Declare a direct dependency locked to pdfplumber's compatible version. Its HTML output saves little work. |
| pypdfium2 | 8–12 | Open a PDFium document once per job, handle native resource lifetimes, segment text, translate indices and clip to the PNG. Declare the existing package directly. |
| PDF.js | 3–6 | Load the original, bundle and dispose of the worker, lay out the text layer and map matches across spans. Add `pdfjs-dist` and browser tests. No conversion worker deployment or backfill. |

The worker estimates include [conversion and its test](../workflows/badgerdoc_convert/tests/test_converter.py#L44-L73),
a layout reader, [adapter contract](../web/frontend/src/shared/api/adapters/types.ts#L149-L164),
[real](../web/frontend/src/shared/api/adapters/real/documents.ts#L43-L65) and
[mock](../web/frontend/src/shared/api/adapters/mock/documents.ts#L95-L113)
data paths, query and tests. They assume the existing page endpoint suffices.
For a small demo, [listing children](../web/frontend/src/shared/api/hooks/use-badgerdoc-documents.ts#L11-L19)
by parent and tag could save adapter changes, but would need pagination
and would load layout for multiple pages.
For old documents, plan a separate layout backfill. Rerunning the current
[conversion activity deletes prior renditions first](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L32-L52).

**Delivery.** For a demo, the worker could attach layout to each PNG's
[JSON metadata](../web/badgerdoc/views/document.py#L150-L171) and the workspace
could load it via the existing [rendition-page route](../web/badgerdoc/api_urls.py#L65-L69).
The [viewer adapter](../web/frontend/src/shared/api/adapters/real/documents.ts#L43-L65)
discards PNG metadata and [prefers DZI URLs](../web/frontend/src/shared/api/adapters/real/documents.ts#L96-L109).
Fetch layout separately in either mode. Check payload size and access before
storing extracted text in general metadata. Word text and four coordinates
alone took about 500 kB for `sample.pdf` and 707 kB for `output.pdf` in compact
JSON across all pages. No workspace, persistence or zoom test ran here.

**Dependency changes measured in temporary copies.** Declaring either Python
library directly retained all 47 resolved packages and versions. Local uv
0.7.14 also rewrote lock timestamp keys, creating unrelated diff noise.
Adding PDF.js 6.5.438 to the frontend lock added 19 entries (18 optional)
and 332 lines, with no existing version changes. An isolated Vite 7.2.7
production build with the [app's static base](../web/frontend/vite.config.ts#L8-L10)
used about 557 kB gzipped for JS, the minified worker and full viewer CSS.
This excludes fonts, CMaps, WASM and PDF bytes. Lazy loading can keep that
cost out of image-only sessions.

### Dependency trust

Checked on 22 December 2026. All four have identifiable upstream maintainers
and published releases. Exact-version OSV queries returned no matches for
the four candidates. That check does not cover every bundled binary.

| Candidate | Evidence and maintenance implications |
|---|---|
| pdfplumber | [Maintained MIT project](https://github.com/jsvine/pdfplumber). Its search API is experimental. The [locked release](https://pypi.org/project/pdfplumber/0.11.9/) lacks PyPI provenance. Keep split-run and crop tests across upgrades. |
| pdfminer.six | [Community-maintained fork](https://github.com/pdfminer/pdfminer.six). The [locked release](https://pypi.org/project/pdfminer.six/20251230/) lacks PyPI provenance and includes the [CMap security fix](https://github.com/pdfminer/pdfminer.six/security/advisories/GHSA-f83h-ghpp-7wcc). The direct HTML output has the weakest fit for this editor. |
| pypdfium2 | [Third-party binding](https://pypi.org/project/pypdfium2/5.6.0/) to native PDFium. PyPI lists GitHub provenance for the tested macOS wheels. The [maintainer warns about untrusted input](https://pypdfium2.readthedocs.io/en/stable/changelog.html#id4) and [concurrent threads](https://pypdfium2.readthedocs.io/en/stable/python_api.html#incompatibility-with-threading). Track native releases and isolate parsing in constrained processes. |
| PDF.js | [Mozilla's official npm package](https://github.com/mozilla/pdf.js). The isolated install passed `npm audit` and signature and attestation checks for all three installed packages. 6.5.438 includes the [6.2.108 security fix](https://github.com/mozilla/pdf.js/security/advisories/GHSA-hq66-cqwq-w95j). Self-host matching app and worker versions, use the text API and leave document scripting disabled. |

The worker already uses PDFium for rendering. Its locked macOS wheel contained
build 7713. [Newer releases](https://pypdfium2.readthedocs.io/en/stable/changelog.html)
include native security fixes. OSV also flagged the worker's [Pillow 12.1.1](../workflows/badgerdoc_convert/uv.lock#L728-L729)
and [cryptography 46.0.5](../workflows/badgerdoc_convert/uv.lock#L412-L413).
Review updates and [worker isolation](../docker-compose.yml#L82-L93) separately
regardless of the converter choice. Advisory matches alone do not establish
that these code paths are affected.
