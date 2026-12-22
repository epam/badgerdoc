# Badgerdoc PDF placeholder editing and download

Reviewers can fill placeholders in Badgerdoc, see saved values in the PDF viewer
and download a filled copy. Use these decisions for the five-hour assignment and
revisit them if the team’s feedback changes the requirements.

[Assignment](TASK.md) · [Planning notes](TASK-PLANNING-NOTES.md) · 22 December 2026

## In scope

- **First PR.** Enable placeholder editing only for newly converted PDFs with
  selectable text and field positions. Keep the existing viewer and original
  download available for older conversions and scans. Document both extension
  paths in the project’s ADRs.
- **ADR-001.** Generate a separate native PDF that preserves the page layout,
  vector graphics, clickable links and working form controls. Reviewers must be
  able to search, select and copy both the filled values and the surrounding text.
  Keep the original file and its download available.
- **Download after acceptance.** Enable the filled PDF download only when the
  document has accepted PDF edits and no pending PDF changes. If a reviewer
  changes `Ada` to `Eva`, accepting uses `Eva` for the next export and reverting
  restores `Ada`.
- **Export failure.** Keep all accepted values and withhold the entire filled copy
  if generation fails. Explain what went wrong, identify the affected page and
  field when known, and let the reviewer retry without accepting again. Keep the
  original download available.
- **ADR-002.** Show HTML alongside the PNG/DZI viewer in the left pane. Keep Agent
  and extraction tabs on the right and preserve pending edits and navigation.
- **ADR-003.** Use pdfplumber in the conversion worker to locate text and each
  placeholder. Render editable inputs in React once detection has finished for
  every page.
- **ADR-004.** Save values in a PDF draft. Only the reviewer’s **Accept** action
  can complete it. Preserve the surrounding text and block IDs. Each accepted
  extraction holds a complete set of field values for the document.
- **ADR-005.** Allow editing PDFs with selectable text before OCR runs. Create the
  extraction on the first edit if needed.
- **ADR-006.** Editing any `#customer_name` updates every `#customer_name` across
  the document. Each occurrence keeps its own position.
- **ADR-007.** Use `pdf-edit` as a dedicated storage tag. Keep the HTML view as
  the only editor for these fields. Leave the generic extraction tabs, OCR results
  and chat workflow selection unchanged.

## Proposed design

**Complete layout.** Compare the distinct page numbers with the source document’s
`total_pages`. A page with no matches counts as processed. A missing or failed
page keeps editing disabled. Refresh incomplete results so reviewers can start as
soon as every page is ready.

**Conversion and editing.** Store words and field positions with each page during
conversion. Use one value per exact placeholder name in the document. For example,
two instances of `#customer_name` on page 1 and one on page 2 share one value and
keep three separate positions. Show accepted values in both the DZI viewer and its
PNG fallback.

**Draft ownership.** Keep the draft and unfinished extraction ID tied to the
document and `pdf-edit`, independent of the selected tab. Reloading restores a
draft. Losing focus, closing the editor or switching tabs never accepts it.
Reverting or leaving the document detaches the unfinished extraction so a later
save cannot publish discarded pages.

**One accepted version.** Carry forward unchanged values and apply edits to every
matching occurrence. Complete the extraction only after all writes succeed. Choose
the latest accepted PDF extraction the reviewer can access, then use that same ID
for the viewer and download. Follow every results page for that ID, even when
another review finishes in the meantime.

**Filled copy.** Generate the file on request, independently of accepting the
extraction. Check access to the document and the selected completed `pdf-edit`
extraction. Match each occurrence in a copy of the original by exact name, page
and position. Check every replacement result and independently read back the
exported text. Withhold the file if any occurrence fails verification.

**First experiment.** Test
[pdf-edit-engine](https://pypi.org/project/pdf-edit-engine/0.2.0/) before adopting
it. Its
[regression test](https://github.com/AryanBV/pdf-edit-engine/blob/main/tests/invariants/test_b_12_multi_match_same_operator.py#L420-L469)
shows that a batch can write a file after replacing only some matches. Include
repeated names in one PDF text instruction, plus the same name elsewhere. Check
[font and layout limits](https://github.com/AryanBV/pdf-edit-engine/blob/main/LIMITATIONS.md)
on the same sample.

## Suggested implementation order

1. Test native text replacement with a representative PDF before choosing a writer.
2. Extract positioned words and placeholders in the conversion worker.
3. Render the HTML inputs and synchronize repeated names across pages.
4. Save, accept, reload and revert complete sets of field values.
5. Display accepted values in the tiled viewer and its PNG fallback.
6. Connect the filled download to the same accepted extraction and verify the copy.
7. Run the regression checks below and record the decisions in the project ADRs.

## Proposed checks

- Open a three-page PDF while pages 1 and 3 are ready. Keep editing disabled until
  page 2 finishes. Verify that a page with zero fields allows editing to start and
  that a failed page keeps it disabled.
- Put `#customer_name` twice in one PDF text instruction and once on another page.
  Replace it with `Ada`, accept and reload. Check all three positions in HTML,
  DZI, PNG and the filled PDF. Verify that the exact token is gone and
  `#customer_name_full` is unchanged. Simulate a partial replacement and confirm
  the file is withheld.
- Include a placeholder split across fonts, adjacent punctuation, vector lines, a
  link and an interactive form field. Open the copy, select and copy the changed
  sentence, follow the link and edit the form field. Check that the lines remain
  vectors and the original file is byte-for-byte unchanged.
- Try a long value and a name such as `Łukasz` on pages with different fonts.
  Force an export failure on page 2. Verify that the error identifies the field,
  no partial PDF downloads, and the original remains available. Reload and retry
  after the fault clears. The same accepted values should export without another
  approval.
- Edit before OCR, switch between Agent and OCR, then reload. Check that the
  values remain a draft, the filled download stays disabled and no second editor
  appears for `pdf-edit`. Revert and confirm the prior accepted copy is available.
  Verify that OCR results and chat still work.
- Fail the save on page 2 after page 1 succeeds. Retry the full edit in one run.
  In another, revert and accept an unrelated edit. Check that the discarded page
  never returns. Repeat after changing documents and check that each document
  retains only its own values.
- Accept `Ada` and `Eva` in overlapping reviews. Confirm that each displayed or
  exported version uses one extraction ID and one name on every page, even if the
  other review finishes during loading.
- Test 19, 20 and 21 saved page records with a results limit of 20. The 21-record
  case must fetch the second batch. Verify the last value after reload and export.
  A field on PDF page 21 alone does not cross this limit.
- Verify that older conversions and scans still open without starting a new
  conversion. Check the original download, page navigation and zoom.

## Deferred to follow-up PRs

- **Older PDFs with selectable text.** Use the original PDF to generate missing
  word and field positions. Preserve existing page images, tiles and extraction
  results. The current conversion job deletes previous renditions before
  rebuilding them, so avoid running it automatically.
- **Scanned PDFs.** Use OCR text and word positions to locate placeholders. Map
  them to the same page coordinates as selectable text. Verify recognition and
  placement before reusing the editing, acceptance and export flow.
