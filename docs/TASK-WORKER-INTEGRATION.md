# PDF draft persistence, review access and integration

22 December 2026 · [Plan](TASK-PLAN.md) · [Decision log](TASK-CLARIFICATIONS.md) · [Results](TASK-IMPLEMENTATION.md)

I connected the [conversion worker](TASK-WORKER-LAYOUT.md), the
[workspace](TASK-WORKER-WORKSPACE.md) and the [native writer](TASK-WORKER-WRITER.md).
The boundary between them is an ordered layout per page and one accepted
extraction ID. The original, its renditions and the OCR results stay independent.

## Decisions and tradeoffs

1. **Wait for the whole document.** The [workspace queries](../web/frontend/src/shared/api/hooks/use-document-workspace.ts)
   refresh an unknown page count or a short page list. The [real adapter](../web/frontend/src/shared/api/adapters/real/documents.ts)
   indexes layout results by page number. A replay of page 1 cannot fill a
   gap at page 2. A failed result blocks editing. Existing images without
   layout data remain usable and never schedule conversion. The mock adapter
   has no source PDFs or layouts, so it leaves editing unavailable and
   reports native export as unavailable. All acceptance runs used real adapters.
2. **Separate local edits from acceptance.** The [PDF hook](../web/frontend/src/features/workspace/hooks/use-pdf-edits.ts)
   stores only changed values in browser session storage keyed by user and
   document. A first change starts a dedicated review. Keep its ID in memory
   so a retry can reuse written pages. Drop that ID on revert or remount.
   Reload restores values and starts a fresh review when needed. This can
   leave unfinished rows. They are never selected as accepted versions.
   A retention policy for abandoned drafts is a follow-up. If browser
   storage fails, the UI warns that reload recovery is unavailable.
3. **Write a complete version.** On explicit acceptance, read the pending
   rows, skip identical pages and write missing or changed ones. The
   [serializer](../web/frontend/src/features/workspace/helpers/pdf-review.ts)
   uses text nodes for values, keeps source tokens in attributes and derives
   block IDs from the original lines. Normalized boxes use the existing
   1000-unit hOCR convention. A complete copy costs one record per source
   page and avoids merging unrelated versions on read.
4. **Validate before publishing.** Django restricts `pdf-edit` creation to
   a visible PDF and a single-tag `Started` review. Only the draft owner can
   write its pages. [Snapshot validation](../web/badgerdoc/pdf_review.py)
   checks every source page, ordered field names, shared values and at least
   one change before completion. A failed write keeps the pending values
   recoverable. Updating the accepted query cache happens after completion.
5. **Pin each read and download.** Choose the newest accessible completed
   review by update time, with ID as the tie-breaker. Read every batch of
   20 rows for that ID and check the page set before showing it. Keep the
   open reader on that version until reload or its own acceptance. Two
   editors can each accept a full version. There is no automatic conflict
   merge. The [download view](../web/badgerdoc/views/filled_pdf.py) checks
   access to both objects, their relationship, status and tag. It repeats
   validation and buffers the entire verified copy before responding.
   Access failures return 404. Verification errors return 422 with safe
   details. An unexpected storage or generation error returns 503.
6. **Keep the existing workflow suite green.** I reproduced the
   [baseline DeepSeek failure](TASK-BASELINE.md#checks-before-implementation)
   before fixing [merged list output](../workflows/badgerdoc_ocr_deepseek_2/badgerdoc_ocr_deepseek_2/activities/ocr_convertors.py).
   The arbitrator reads `ocr_line` elements. The converter now wraps the
   existing list with its bounding box and advances the line ID once.
   This fixes the production output exercised by the unchanged regression.

## Verification

I ran the targeted adapter, workspace and extraction tests, then the
full frontend, Django, workflow and PDF editing suites. In headed Playwright
I checked M1, M2, M4, M6, M8 and M9. The workspace, writer and layout
workers covered M3, M5 and M7 respectively. The [report](TASK-IMPLEMENTATION.md)
records the build, commands and evidence, including the two partial export
faults, interrupted saves, concurrent reads and the legacy conversion.
No existing test, fixture, binding or acceptance requirement changed.
