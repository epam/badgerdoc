# How we reached the PDF editing plan

**22 December 2026** · [Implementation plan](TASK-PLAN.md) · Reviewed against
`main` and `feat/in-place-pdf-editing` at `76b1996`.

The [five-hour assignment](TASK.md#L3-L20) asks reviewers to edit placeholders
in HTML, save values to an extraction and see them in the PDF viewer. During
planning we added a separate download and decided what a reviewer should get
when a document contains the same field several times.

## Starting decisions

The team had been asked about output, repeated names and extraction ownership.
The [original questions](TASK-CLARIFICATIONS.md#L7-L18) were still awaiting a
reply. We agreed to proceed with the following working decisions and revisit
them if the team answers differently.

- **ADR-001.** Keep the uploaded PDF intact. Reviewers need a separate filled
  copy as well as the saved values in the viewer.
- **ADR-006.** Treat every exact match as the same field across the document.
  Changing the second of three `#customer_name` inputs to `Ada` updates all three.
  Keep each position and the original name so the field is still identifiable
  after the visible text changes. `#customer_name_full` stays separate.
- **ADR-007.** Give PDF edits a dedicated tag. Agent has no active OCR tag, and
  [other manual edits also use `user-input`](../web/frontend/src/features/workspace/hooks/extraction-api/use-extraction-api.ts#L12-L38).
  A separate tag lets the reviewer reopen the same values from either tab.

## What we kept from the earlier design

**Workspace and saving (ADR-002, ADR-004 and ADR-005).** Keep HTML next to the
image in the [left pane](../web/frontend/src/features/workspace/page.tsx#L540-L576).
The right pane stays available for Agent and OCR. Embedded text lets editing
start before OCR, including when there are no extraction pages yet. The first
edit can create a draft. The review below narrowed how that draft is saved.

**Conversion (ADR-003).** The [earlier comparison](TASK-ARCHITECTURE.md#L167-L194)
found all three fields with pdfplumber, including a font change and a word split
across a PDF text array. The [worker already opens every page](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L63-L89)
with it. That kept the first change small. The comparison also found
[more precise placement with PDFium](TASK-ARCHITECTURE.md#L220-L236), so cropped
and rotated pages deserve particular attention when checking the viewer.

## How the scope changed during the session

1. **Search and selection.** An image-only download would lose text selection.
   We chose to keep both the inserted values and surrounding text searchable
   and copyable. Covering a placeholder visually could leave it in search results.
2. **When to download.** We chose the accepted version over a live draft.
   If `Ada` was accepted and `Eva` is pending, the filled download stays disabled.
   Accepting makes `Eva` available. Reverting restores `Ada`.
3. **Which documents to support first.** We chose newly converted PDFs with
   selectable text. [Existing page images lack field positions](TASK-BASELINE.md#L5-L8),
   and the [conversion job deletes old renditions](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L34-L52).
   A follow-up PR can add positions safely. A separate PR can use OCR for scans.
4. **Native PDF structure.** Rebuilding page images with a searchable text layer
   would meet the text requirement but lose native graphics and interactive
   elements. We chose to edit text in a copy of the source PDF so vector
   graphics, links and working form controls survive.
5. **Failure behavior.** A font may lack a character needed for a name such as
   `Łukasz`. A failed export should preserve the accepted extraction, explain
   the failure and allow a retry. The original remains available throughout.

## What the Ponytail review changed

We adopted all seven findings. These examples explain the safeguards in the
[plan](TASK-PLAN.md#proposed-design) and its [checks](TASK-PLAN.md#proposed-checks).

1. **Require explicit acceptance.** [Reload recovery](../web/frontend/src/features/workspace/page.tsx#L253-L259)
   calls the acceptance handler, and the [generic editor](../web/frontend/src/features/workspace/components/extraction-editor/extraction-editor.tsx#L132-L135)
   can do the same when it closes. Restoring a PDF draft must leave it pending.
2. **Detach discarded drafts.** The [save hook](../web/frontend/src/features/workspace/hooks/extraction-api/use-extraction-api.ts#L24-L42)
   retains an unfinished extraction. If page 2 fails after page 1 saves, an
   unrelated edit could bring page 1 back after a revert. Drop the reference
   on revert or document change.
3. **Read one accepted version.** The [existing query](../web/badgerdoc/views/extraction_page.py#L483-L501)
   picks the newest row for each page. Overlapping reviews could mix `Ada` and
   `Eva`. Carry all field values into each accepted extraction and use its ID
   for both display and download.
4. **Wait for every page.** The [worker uploads pages individually](../workflows/badgerdoc_convert/badgerdoc_convert/activities/pdf.py#L63-L89).
   Page 1 can be visible while page 2 still has undiscovered matches. Count
   successfully processed pages, including pages with zero matches.
5. **Keep one editor.** The initial proposal registered a new tag. The
   [workspace turns registered tags into tabs](../web/frontend/src/features/workspace/components/workspace-tabs.tsx#L67-L85),
   which would introduce another editor. Keep `pdf-edit` as a storage tag only.
6. **Check every replacement.** The proposed writer’s [own test](https://github.com/AryanBV/pdf-edit-engine/blob/main/tests/invariants/test_b_12_multi_match_same_operator.py#L420-L469)
   demonstrates a partially edited output when several matches share one PDF
   text instruction. Verify every result and read the output independently
   before releasing the file.
7. **Test actual pagination.** The [API returns 20 records by default](../web/badgerdoc/views/_pagination.py#L9-L20).
   A document with edits only on pages 1 and 21 has two records. Testing 19,
   20 and 21 saved records catches a client that stops after the first batch.

## Handoff at the end of planning

The first experiment is native text replacement. [pdf-edit-engine](https://pypi.org/project/pdf-edit-engine/0.2.0/)
remains a candidate. The earlier converter checks establish detection only.
Use the repeated-field example to test writing, reading back the text and
preserving interactive elements before adopting a dependency.

The session ended at planning. The team’s clarifications and the export
experiment were still outstanding when these notes were saved.

## Implementation follow-up

The [writer trial](TASK-WORKER-WRITER.md#what-the-first-experiment-changed)
found both missed and unintended replacements. The [decision log](TASK-CLARIFICATIONS.md)
records the resulting writer choice and the paths for legacy PDFs and scans.
The [implementation report](TASK-IMPLEMENTATION.md) links the four worker
notes and the checks for all seven review findings.
