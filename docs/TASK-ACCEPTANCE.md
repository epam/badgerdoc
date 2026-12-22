# In-place PDF editing acceptance gate

The implementing agent must pass **both** the full automated run and **M1–M9**
below on the candidate build before reporting success. Report incomplete work
if a check fails, is skipped, is blocked or lacks evidence. A successful upload,
the fixture tests alone or an existing regression suite cannot establish a pass.

Use [TASK](TASK.md) requirements 1–6, [the plan](TASK-PLAN.md) and
[planning decisions](TASK-PLANNING-NOTES.md). The plan resolves the earlier
[open ADR questions](TASK-CLARIFICATIONS.md) for this assignment. Keep the
original and a separate native copy, share exact names document-wide and use
a dedicated `pdf-edit` extraction. See [the architecture checks](TASK-ARCHITECTURE.md)
for crop, rotation and editor risks.

## Run on a disposable local stack

1. Build the candidate SPA, Django and conversion worker. Use the
   [stack instructions](../CLAUDE.md) and [baseline notes](TASK-BASELINE.md).
   Use real adapters, PostgreSQL, working storage, automatic PNG and DZI
   conversion, the bundled OCR tags and manual OCR. Verify that Chrome can
   reach the original and PNGs. The automated browser maps `minio` to loopback.
2. Install Chrome and uv. Run from the repository root. The test account
   needs upload, review and cleanup access on `http://localhost`. The suite
   uses `BADGERDOC_TOKEN` from the environment or the local Compose `.env`.
   It creates synthetic PDFs and deletes only the documents it created through
   the API. After an interrupted run, check for leftover test uploads.
3. Run the following commands. Use `PDF_EDIT_HEADED=1 make test_pdf_edit` to
   watch the browser. Run existing checks for affected packages as described
   in [CLAUDE.md](../CLAUDE.md) and compare with the baseline.

```sh
make pdf_edit_samples
make test_pdf_edit
```

[Workspace tests](../acceptance/pdf_edit/test_workspace.py) exercise the
browser, including a separate session, OCR context, DZI and forced PNG.
[Integration tests](../acceptance/pdf_edit/test_integration.py) verify real
saved pages, incomplete layout, failed writes, version consistency, pagination
and delivery failure. [Reader controls](../acceptance/pdf_edit/test_samples.py)
exercise the download checks before the feature exists. Run just those offline
with the command below. The full suite should fail on the original build.

```sh
uv run --isolated --no-project --no-env-file --with-requirements acceptance/pdf_edit/requirements.txt python -m pytest -q acceptance/pdf_edit/test_samples.py
```

**Binding the tests during implementation.** New labels are provisional.
[Browser actions](../acceptance/pdf_edit/workspace.py) assume the current
HTML page is visible, the textboxes have their exact token as accessible name,
the PDF actions read “Accept PDF edits”, “Revert PDF edits” and “Download filled…”
and viewer values are readable inside “Document viewer”. Adapt these bindings
to the delivered controls, including opening HTML or scoping to a visible page
if needed. If values are painted on canvas, verify their rendered text and
position with an equivalent visual check. The missing-page and interrupted-save
faults use the current rendition list and extraction-page API. Move the fault
to the equivalent boundary if the public contract changes. Confirm it fires.
Preserve every outcome and rerun the full suite. Never substitute mocked success,
weaken an assertion or mark a case skipped to obtain a pass.

## Manual scenarios in headed Playwright

Use a fresh Playwright browser context, sign in to the local UI and upload the
generated files from `.cache/pdf-edit/` through **Upload**. Use fresh copies
unless a scenario calls for an existing version. Inspect the accessibility
snapshot and screenshots at each checkpoint. Use the browser's PDF viewer
for selection, links and forms. Keep evidence local and synthetic. Omit
credentials, request headers, storage URLs and unredacted network traces.

### M1 · Readiness and failed conversion (requirements 1–3, ADR-003/005)

Open `readiness.pdf` during conversion. Hold the second page's layout result
at the delivery boundary, leaving pages 1 and 3 available. Replay page 1 once.
Attempt keyboard and mouse edits. No field can change and no review starts.
Release the successful zero-match page 2. Without a reload, edit page 3 and
verify the same value on page 1. Repeat with page 2 reporting a **failed**
layout. Wait through a refresh. Editing stays blocked, images and original
download still work. Record the observed page numbers and both outcomes.

### M2 · Repeated values, draft and viewer (requirements 2–5, ADR-002/004–007)

Open `form.pdf` before OCR. Keep Agent visible on the right. Check “To” and
“CC” on page 1 and “For” on page 2. Each has a separate editable position.
Change the second occurrence to `Ada`. Verify all three inputs, the separate
`#customer_name_full`, labels, comma and periods. Tab away, switch to OCR
and back, close/reopen the HTML view if available, then reload. The draft
remains editable and unaccepted. No filled copy is available. Accept once,
reload, and inspect all three positions in HTML and DZI. Change to `Eva` on
page 2. Confirm download is unavailable. Revert to `Ada`, then repeat and
accept `Eva`. Verify each downloadable version and the unmodified original.

### M3 · Alignment in both image modes (requirements 2, 4–5, ADR-002/003)

On `form.pdf` and `placement.pdf`, accept `Ada`. Compare each occurrence in
HTML and the page image, including all eight rotation/crop combinations.
Expect one field per page of `placement.pdf`. Poppler reads all eight.
The default pdfplumber 0.11.9 search missed the four at 180° and 270°
in the pre-implementation check. Include those pages in the comparison.
Zoom in, pan, change pages, switch views, resize the split and fit the page.
The same page stays selected and switching views preserves zoom and position.
Check for stray underscores, clipped values, duplicates, displaced text or
covered punctuation. Repeat in a new context with the DZI list fulfilled
as `[]` using Playwright routing. Confirm actual PNG responses and read-only
box controls. Repeat after a DZI open failure. Capture both image modes.

### M4 · Native copy (requirement 4, ADR-001/006)

Download filled `form.pdf` after accepting `Ada`. Search and copy
`To: Ada, CC: Ada.` and `For: Ada.` into plain text. Search for the old
exact token, distinguishing the remaining longer name. Check all surrounding
text, page dimensions, line placement and vector sharpness. Activate
“Instructions” and verify the link target `https://example.org/` (intercept
navigation locally). Type initials, save the copy and reopen it. The field
remains editable with the new initials. Compare the original download to
the uploaded fixture with `cmp`. They must be byte-identical.

### M5 · Failed generation and atomic delivery (ADR-001/004/006)

Try `Łukasz` across the two fonts and a value longer than the available line.
Accept and reload. Values must survive exactly. A supported export must be
legible, selectable and complete. If unsupported, require the safe failure
below. Separately inject **both** deterministic faults on the test server
with a supported value, such as `Ada`.

1. Make the writer leave the second name in the first instruction unchanged
   while reporting success. Exercise the real output verification.
2. Make the writer fail on page 2 at `#customer_name` after page 1 succeeded.

For each, observe zero download events and no partial PDF response. Verify
an actionable explanation with the affected page and field when known,
the original still available and the accepted review unchanged. Clear the
fault, reload and retry. The complete copy must use the same review without
a second Accept. An offline browser test covers delivery failure only.
Record the actual fault setup and verification for each run.

### M6 · Partial saves and document isolation (ADR-004/007)

Start from accepted `Ada`. Change to `Eva`. Fail **all** page 2 writes
including retries after page 1 persists. Check Django still has only the
prior completed review, the failed draft is recoverable and the filled
download is blocked. Run each recovery on a fresh copy.

- Restore writes and retry. One complete new review has `Eva` everywhere.
- Revert, change only `#some_text` to `R42` and accept. Reopen and verify
  `Ada` and `R42` in the viewer, saved pages and export.
- Navigate to a second document in the same workspace via the task queue
  or hierarchy. Accept `Bea` there. Return, discard any pending changes and
  repeat the unrelated edit. No discarded page or other document's value
  reappears. Check both documents after reload.

### M7 · Pagination, overlap and access (requirements 4–5, ADR-004/007)

Use each `ledger-19.pdf`, `ledger-20.pdf` and `ledger-21.pdf`. Fill the shared
name and a unique final reference. Check the actual saved record counts with
a result limit of 20. Require a second batch for 21 and verify the last
reference after reload and export.

On 21 records, accept `Ada` / `R42`. In a fresh reader, use Playwright to
hold the next batch after 20 results. Accept `Eva` / `R99` in another session
before releasing the batch. Record the review IDs. The in-flight read must
finish with one coherent ID. Every page and the download must match the
displayed version. A fresh authorized reader gets the latest complete version.
With disposable test accounts, verify the export denies missing document
access, missing review access, an unfinished review, an OCR review and a
review from a different document. Check that a newer inaccessible review
cannot hide or replace the latest accessible one. No denied request yields
PDF bytes or private field values.

### M8 · Existing review workflow (requirement 5, ADR-002/004/007)

Use two OCR results on the same form. On both document and task routes,
select a block, add block/page/document context, note the selected workflow
and verify the reference points to the correct document, extraction, page
and block. Leave unsaved editor text, switch viewer modes and edit a PDF
field. Check selection, highlights, dirty prompts and chat guards. Revert
one draft and accept the other, then reverse roles. No implicit approval,
lost text or new generic PDF editing tab is allowed. Check existing review
actions, navigation, tag and workflow selection, then reopen both OCR
results and resolve their references. Use a local test helper for submission.

### M9 · Older renditions and scans (requirements 5–6, ADR-003/005)

Use `scan.pdf` and a selectable PDF converted on the pre-feature worker
(retain its images before upgrading). Record rendition IDs and existing
extractions. Open, zoom, fit, change pages and download the original.
Neither document should offer editable fields or a filled copy. Verify no
conversion was triggered and both sets of records remain intact. Check
the project ADRs record the converter and writer decisions, assumptions,
outstanding questions, safe backfill for older files and the OCR path for scans.

## Evidence required in the implementation report

Include the tested revision/build, browser, commands, automated totals and
existing regression results. For **each** M1–M9 give the result, observation
and local evidence path (screenshot, copy comparison or sanitized test log).
Include review IDs, batch counts and fault outcomes where relevant. Report
outstanding defects and unavailable checks explicitly. Rerun affected manual
cases and the full automated gate after fixes.
