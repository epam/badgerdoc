# PDF editing implementation and verification

22 December 2026 · [Assignment](TASK.md) · [Plan](TASK-PLAN.md) ·
[Planning history](TASK-PLANNING-NOTES.md) · [ADRs](TASK-CLARIFICATIONS.md) ·
[Acceptance gate](TASK-ACCEPTANCE.md)

**514 automated tests passed and all nine headed Playwright scenarios passed.**
No mandatory checks failed, were skipped, were blocked or lack evidence.
The implementation covers newly converted PDFs with selectable placeholders.
Accepting publishes a complete `pdf-edit` extraction. Download filled PDF
generates a separate native copy of that version. A failed export keeps
the accepted edits and releases no PDF bytes.

## Tested build

- Compared with `main` at `76b1996ba446b0e75cb422a51b75e8979236a428`.
  The tested working tree on `feat/in-place-pdf-editing` includes the
  [36 implementation files](#changed-files) below. Its local manifest
  `.cache/implementation/candidate.sha256` has SHA-256
  `c58f4cdd400d463d9c83062e0e368ce96052a7bd80a9524ddda684fa55351483`.
- The local Compose stack ran PostgreSQL, MinIO, Temporal, Django, the
  real SPA adapters and five conversion workers. PNG and DZI conversions
  were automatic. The bundled OCR workflows stayed manual. Chrome mapped
  `minio` to loopback for PNGs and original downloads.
- Django served `index-BNWbf2v_.js` and `index-B8ga_0vn.css`.
  The web image manifest list starts with `sha256:d3c0c66d176f` and the
  converter with `sha256:4fc9ac146047`. Running Django, conversion and
  DeepSeek worker files matched the corresponding source hashes.
- [Layout](TASK-WORKER-LAYOUT.md), [workspace](TASK-WORKER-WORKSPACE.md)
  and [writer](TASK-WORKER-WRITER.md) work ran in parallel. The
  [integration note](TASK-WORKER-INTEGRATION.md) covers draft recovery,
  version selection, permissions and the baseline OCR correction.

## Automated results

| Existing suite | Passed | Local log under `.cache/implementation/` |
| --- | ---: | --- |
| PDF acceptance, 4 sample controls, 6 workspace and 9 integration cases | 19 | `automated-final.log` |
| Django | 180 | `django.log` |
| Frontend, 21 test files | 239 | `frontend-final.log` |
| Workflow packages, 35 common, 1 convert, 1 lifecycle, 4 arbitrator, 20 DeepSeek OCR 2 and 15 DotsOCR | 76 | `workflows.log` |
| Total, excluding repeat and targeted runs | **514** | |

The focused runs passed 4 reader controls, 6 browser cases, 62 Django
extraction tests, 166 API and workspace tests and 152 viewer and workspace
tests. The final gate passed twice after the UI and writer changes. The
last run took 63.08 seconds. TypeScript, ESLint, the production build and
read-only Black and isort checks on all 16 changed Python files passed.

The [baseline](TASK-BASELINE.md#checks-before-implementation) had one failing
DeepSeek list test. I reproduced it, fixed the converter's missing
`ocr_line` wrapper and reran all six packages. The shared storage tests
used a clean environment so their own bucket settings took effect. SHA-256
checks confirmed all 60 protected files, including the complete blind suite,
bindings, fixtures, existing tests, gate and Makefile, stayed unchanged.

## Headed Playwright results

The workspace runs used Chrome 159.0.8154.113 at 1600 × 1000, fresh signed-in
contexts and UI uploads of the synthetic fixtures. Firefox 162.0.1 at
1400 × 1200 opened the actual downloaded file in M4. I reviewed screenshots
and accessibility snapshots. Evidence names below are relative to the
local directory `.cache/implementation/evidence/`. The logs and screenshots
are local only. IDs refer to the disposable test data before cleanup.

### M1 · Readiness and failed conversion — passed

Document 4106 delivered pages 1, 3 and a replay of 1. Mouse and keyboard
attempts started no review. Releasing the zero-match page 2 unlocked editing
without a reload. Editing page 3 updated page 1. Document 4445 delivered
1, 3, 1 and failed page 2. A refresh kept editing locked, with working images
and a byte-identical original.

Evidence includes `M1.log`, `M1-missing-locked.png`, `M1-released.png`
and `M1-failed-locked.png`.

### M2 · Repeated values, draft and viewer — passed

On document 4526 before OCR, editing the second recipient updated all three
positions. The longer name, labels and punctuation stayed intact. Draft 34
remained unaccepted across blur, tab and HTML changes. Reload restored its
values without enabling download. Accepting created review 36 with Ada.
A pending Eva disabled download. Revert restored Ada. Accepting Eva produced
review 38. Both versions matched HTML, DZI and PDF after reload. Original
downloads passed `cmp`.

Evidence includes `M2.log`, `M2-restored.png`, `M2-Ada-first.png`,
`M2-Ada-next.png`, `M2-Ada.pdf`, `M2-reverted.pdf` and `M2-Eva.pdf`.

### M3 · Alignment in both image modes — passed

Form 4049 used review 28 and placement 4524 used review 35. Across 30 page
views and 33 instances of Ada, all eight rotation and crop combinations
aligned without clipped text, duplicate fields, visible underscores or
covered punctuation. DZI tiles loaded normally. Empty DZI lists and ten
HTTP 503 descriptor failures both produced real PNG responses with drawing
disabled. The largest rendered center difference from the worker position
was 0.015 CSS pixels per axis. Visual inspection checked the ink separately.
After zoom and pan, toggling HTML moved the viewport by at most 0.12 CSS
pixels. Resizing the split by 88 pixels and fitting preserved the page.

Evidence includes `M3-alignment.json`, `M3.log`, `M3-form-dzi-p1-view.png`,
`M3-placement-png-p8-view.png` and `M3-placement-failed-p8-view.png`.

### M4 · Native copy — passed

Firefox's whole-word search found “To: Ada, CC: Ada.” and “For: Ada.”
once each in review 36. Both selections pasted correctly into a plain
textbox. The exact old token had zero hits and `#customer_name_full` had
one. Both 330 × 204 point pages retained the surrounding text and the
vector rule, checked with the independent reader and at 400% zoom.
Clicking Instructions reached `https://example.org/` under local interception.
I typed AB, saved the live form with the built-in PDF.js
`pdfDocument.saveDocument()` method because the toolbar opens a native
dialog, and reopened it in a fresh tab. The initials persisted and the
field remained editable. The original passed `cmp`.

Evidence includes `M4.log`, `M4-search.log`, `M4-paste-1.png`,
`M4-paste-2.png`, `M4-zoom-400.png`, `M4-resaved.pdf` and `M4-reopened.png`.

### M5 · Failed generation and atomic delivery — passed

Four failures returned HTTP 422 naming the page and `#customer_name`,
with zero PDF bytes and zero download events. All accepted values survived
reload and every original passed `cmp`.

| Document and review | Fault and observed result |
| --- | --- |
| 4107 / 29 | The original font could not encode Łukasz on page 1. The value stayed saved. |
| 4482 / 32 | A 104-character value exceeded the available width on page 1. All characters stayed saved. |
| 4992 / 39 | The encoder returned the second original token unchanged. Both pages were generated, then independent verification rejected page 1. |
| 5324 / 42 | The encoder raised on page 2 after page 1 succeeded. No incomplete copy reached the browser. |

For the last two cases a one-request Django server inside the web container
ran the candidate with a process-local encoder fault. Playwright relayed the
real view response. Clearing the fault and reloading yielded a verified copy
for the same review without accepting again.

Evidence includes `M5.json`, `M5-partial-blocked.png`, `M5-exception-blocked.png`,
`M5-partial-retry.pdf` and `M5-exception-retry.pdf`.

### M6 · Partial saves and document isolation — passed

On each fresh form, Playwright returned 503 for every page 2 write after
page 1 persisted. Only the prior completed review was visible. The draft
remained recoverable and download stayed blocked.

| Document | Prior Ada review | Partial review | Result after recovery and reload |
| --- | ---: | ---: | --- |
| 5326 | 43 | 44 | Restoring writes and retrying completed 44 with Eva everywhere. |
| 5398 | 45 | 46 | Revert and an unrelated reference edit produced 47 with Ada and R42. |
| 5435 | 48 | 49 | Via the task queue, document 5472 accepted Bea in 50. Returning and reverting on 5435 produced 51 with Ada and R42. |

The persisted rows, viewer and downloads agreed. No discarded Eva or value
from the other document reappeared. Evidence includes `M6.log`,
`M6-queue-interrupted.png`, `M6-queue-reopened.png` and `M6-queue-other.pdf`.

### M7 · Pagination, overlap and access — passed

At a limit of 20 records, documents 4086, 4473 and 5029 yielded batches
of [19], [20] and [20, 1] for reviews 30, 33 and 40. The final reference
survived reload and export. With batch two of 40 held, another session
accepted 41. The in-flight reader and a user without access to 41 saw
Ada and R42 in 40. A fresh authorized reader saw Eva and R99 in 41.
Every displayed and exported page matched its review.

Missing document access, missing review access, unfinished review 52,
OCR review 53 and review 41 requested on document 4086 each returned
404 without PDF bytes or private values. Both positive controls returned
200. Evidence includes `M7.log`, `M7-held-last.png`, `M7-fresh-last.png`,
`M7-filtered-last.png`, `M7-held.pdf` and `M7-fresh.pdf`.

### M8 · Existing review workflow — passed

On document 6875 and task 3, seeded OCR reviews 78 and 79 used the real
API. The document route used Mineru workflow 12 and produced OCR review
80 and PDF review 81. The task route used Paddle workflow 15 and produced
OCR review 83 and PDF review 84. On both routes I reverted OCR and
accepted PDF edits, then reversed the actions. Selection, highlights,
dirty prompts, chat guards, workflow choice and navigation survived.
Reopening resolved document, page 1 and block `block_1_1` against the
correct OCR review. The reserved tag opened Agent without a generic PDF
tab. A local helper checked the outgoing workflow and passed the prompt
to Django's reference parser without calling an inference service.

Evidence includes `M8.log`, `M8-documents-one-both-dirty.png`,
`M8-tasks-accepted-references.png` and `M8-both-MineruOK-references.png`.

### M9 · Older renditions and scans — passed

Selectable document 3469 retained pre-upgrade renditions 3470 and 3471.
Scan 6683 retained renditions 6692 and 6693. Both started and ended with
zero extractions. Opening, zooming, fitting, turning pages and downloading
the originals caused no writes or conversions. Neither offered fields or a
filled download. Both originals passed `cmp`. The [decision log](TASK-CLARIFICATIONS.md)
records the writer, converter, assumptions, outstanding team questions
and [separate follow-up PRs](TASK-CLARIFICATIONS.md#follow-up-prs).

Evidence includes `M9-original.json`, `M9.log`, `M9-retained-next.png` and
`M9-scan-next.png`. After the runs I verified all 24 manual uploads by ID,
uploader, name, PDF type, parent and SHA-256 against the generated fixtures.
I removed those uploads through Django and confirmed 404 for each. The
automatic suite removed its own uploads and M7 removed its three temporary
accounts. See `.cache/implementation/cleanup.log`.

## Commands

The local Compose override binds services to loopback and uses the
[baseline MinIO workaround](TASK-BASELINE.md#fresh-installation).
The commands below group the build and validation steps by purpose.
The M9 control was uploaded before upgrading the converter.

```sh
export UV_CACHE_DIR="$PWD/.cache/uv" UV_PYTHON_INSTALL_DIR="$PWD/.cache/pythons"
make pdf_edit_samples
make build_base
docker compose -f docker-compose.yml -f .cache/check/localhost.yml build badgerdoc_convert web badgerdoc_ocr_deepseek_2
docker compose -f docker-compose.yml -f .cache/check/localhost.yml up --no-deps -d badgerdoc_convert web badgerdoc_ocr_deepseek_2
docker compose -f docker-compose.yml -f .cache/check/localhost.yml restart badgerdoc

uv run --isolated --no-project --no-env-file --with-requirements acceptance/pdf_edit/requirements.txt python -m pytest -q acceptance/pdf_edit/test_samples.py
uv run --isolated --no-project --no-env-file --with-requirements acceptance/pdf_edit/requirements.txt python -m pytest -q -x acceptance/pdf_edit/test_workspace.py
make test_specific TEST="badgerdoc.tests.test_extraction badgerdoc.tests.test_extraction_page"
make test
make test_pdf_edit

(cd web/frontend && npm run test:run -- src/shared/api src/features/workspace)
(cd web/frontend && npm run test:run -- src/components/collection-viewer src/features/workspace)
(cd web/frontend && npm run test:run && npm run types:check && npm run lint && npm run build)

for package in badgerdoc_common badgerdoc_convert badgerdoc_lifecycle badgerdoc_ocr_arbitrator badgerdoc_ocr_deepseek_2 badgerdoc_ocr_dotsocr
do
  (export UV_PROJECT_ENVIRONMENT="$PWD/.cache/venv-$package"
   cd "workflows/$package" && uv run --no-env-file --frozen env -u BADGERDOC_OBJECT_STORAGE_BUCKET pytest -q)
done

shasum -c .cache/implementation/blind.sha256
shasum -c .cache/implementation/candidate.sha256
awk '/\.py$/{print $2}' .cache/implementation/candidate.sha256 | xargs .venv/bin/black --check
awk '/\.py$/{print $2}' .cache/implementation/candidate.sha256 | xargs .venv/bin/isort --check-only
git diff --check
```

The local walkthroughs used `PYTHONPATH="$PWD/.cache/implementation:$PWD/acceptance/pdf_edit"`
and the same isolated Python environment as the gate. The command pattern
was `uv run --isolated --no-project --no-env-file --with-requirements acceptance/pdf_edit/requirements.txt python -u .cache/implementation/m1.py`.
The corresponding helpers were `m1.py` through `m9.py`, with `m4find.py`,
`m7_settled.py` and `m8pre.py` for additional checks and setup. Firefox
used `PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/implementation/browsers"`.
These local helpers depend on the disposable records from the walkthroughs.

## Limits and follow-up

- No outstanding defect was observed in the required scenarios. Native
  export depends on unambiguous text positions, supported original fonts
  and sufficient space. Unrepresentable values stay accepted and the
  download remains blocked. The preview assumes a white background and
  compresses long values. Older conversions and scans remain read-only.
- Draft values survive reload in the same browser session. Detached
  unfinished rows can accumulate. Concurrent full reviews stay separate
  and the newest accessible completed review wins on reopen.
- The [team questions](TASK-CLARIFICATIONS.md#L7-L18) remain provisional.
  The mock adapter has no native PDF source. Live OCR inference and external
  chat delivery were outside the manual gate, which uses a local helper.
- Contrary to the shorthand in [CLAUDE.md](../CLAUDE.md#L62), Vite writes
  `dist/` and the Docker build stages those files for Django. The existing
  root uv workspace lists `docs/` without a project manifest. The isolated
  gate warns and runs successfully. Other nonblocking messages included
  SWIG deprecations, Node storage warnings and Vite's large bundle warning.
  Regenerating the web lock for the writer also incorporated the existing
  Pillow declaration.

## Changed files

The implementation manifest covers the following 36 files. Each row uses
paths relative to its directory.

| Directory | Files |
| --- | --- |
| `web/` | `pyproject.toml`, `uv.lock` |
| `web/badgerdoc/` | `api_urls.py`, `pdf_review.py`, `views/extraction.py`, `views/extraction_page.py`, `views/filled_pdf.py` |
| `web/badgerdoc/pdf_edit/` | `__init__.py`, `errors.py`, `reader.py`, `writer.py` |
| `web/frontend/src/components/collection-viewer/` | `collection-viewer.tsx`, `config.ts`, `pdf-overlay.ts`, `use-extraction-highlights.ts`, `use-osd-viewer.ts`, `viewer-toolbar.tsx` |
| `web/frontend/src/features/workspace/` | `page.tsx`, `components/pdf-fields.tsx`, `helpers/pdf-review.ts`, `hooks/use-pdf-edits.ts` |
| `web/frontend/src/shared/api/` | `adapters/types.ts`, `adapters/mock/documents.ts`, `adapters/mock/extractions.ts`, `adapters/real/documents.ts`, `adapters/real/extractions.ts`, `badgerdoc/transformers.ts`, `badgerdoc/types.ts`, `hooks/use-document-workspace.ts` |
| `workflows/badgerdoc_common/badgerdoc_common/` | `activities/document.py`, `badgerdoc_http.py` |
| `workflows/badgerdoc_convert/badgerdoc_convert/` | `activities/dzi.py`, `activities/pdf.py`, `converters.py`, `pdf_layout.py` |
| `workflows/badgerdoc_ocr_deepseek_2/badgerdoc_ocr_deepseek_2/` | `activities/ocr_convertors.py` |

The [plan](TASK-PLAN.md) and [planning history](TASK-PLANNING-NOTES.md)
are separate Markdown files. The implementation updates the history and
[ADRs](TASK-CLARIFICATIONS.md) and adds this report and the four linked
worker notes. The existing assignment, architecture map, baseline, test
files and local gate instructions remain unchanged.
