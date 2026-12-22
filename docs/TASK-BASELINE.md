# In-place PDF editing · baseline limitations

The feature branch and `main` both pointed to
[`76b1996`](https://github.com/epam/badgerdoc/commit/76b1996ba446b0e75cb422a51b75e8979236a428)
when these checks ran, before any [PDF editing work](TASK.md).
**The assignment can proceed on the configured stack.** For the demo, use a
selectable PDF processed with the [ADR-003](TASK-CLARIFICATIONS.md#adr-003--choose-the-pdf-to-html-converter)
layout step once implemented. Existing PNG and DZI files lack field bounds.

## What can affect the demo

- **Blank viewer after upload** ([#1076, screenshots and request log](https://github.com/epam/badgerdoc/issues/1076#issuecomment-7950539675)).
  The workspace requested DZI and PNG pages before conversion finished. Both
  requests returned `200 []`. The Agent tab showed success, but the viewer
  made no further page requests during the first 59 seconds. Reloading showed
  both pages. If this happens, reload **before** editing. A blank viewer on a
  previously processed PDF needs separate investigation.
- **Access to the original PDF.** DZI tiles can load through Django even when
  the browser cannot resolve `minio` for the original PDF or PNG fallback.
  The backend fetched the original successfully. The host needed the
  [README hostname mapping](../README.md#mlx-on-macos) or a browser-specific
  equivalent. PNG loading worked with the browser mapping. The selected
  pdfplumber approach reads the original in the worker. Check the browser's
  **Download original** action and PNG fallback separately.

## Fresh installation

1. **Object storage** ([#1144](https://github.com/epam/badgerdoc/issues/1144)).
   Docker could not pull `minio/minio:latest`. The local run used a Compose
   override with MinIO built from [upstream source](https://github.com/minio/minio/commit/7aac2a2c5b7c882e68c1ce017d8256be2feea27f).
2. **Workflow registration** ([#1146](https://github.com/epam/badgerdoc/issues/1146)).
   On an empty database, the registry fixture references user ID 1 before
   the [first admin is created](../README.md#post-setup-configuration).
   The web app starts with zero workflows. On the disposable database,
   rerunning the fixture loader after creating that admin restored all seven
   entries, including automatic PDF → PNG and PNG → DZI conversion. Recreate
   workers after setting `BADGERDOC_TOKEN` in `.env` so they pick it up.
3. **Optional local OCR.** [`make start_mlx`](../Makefile#L42-L50) first
   force-stops processes on ports 11434–11436. If Ollama or another service
   is using a port, start the required model separately on an unused port
   and point its worker there.

## Checks before implementation

| Check | Result |
| --- | --- |
| Django · `make test` | 180 passed |
| Frontend · `npm run test:run` in `web/frontend` | 239 passed |
| Workflows · `uv run --no-env-file --frozen pytest -q` per package in a clean shell | 75 passed, 1 failed across common, convert, lifecycle, arbitrator, DeepSeek OCR 2 and DotsOCR |
| Playwright · Chrome, generated PDFs and PNGs | Upload succeeded. Navigation, zoom and fit worked once pages loaded. |
| PNG and DZI comparison | Verified 78 tiles across six pages. Dimensions matched at every level and full-resolution pixels matched the PNGs. |

The workflow failure was DeepSeek OCR 2's `test_list_block_wrapped_in_ocr_line`
([#1143](https://github.com/epam/badgerdoc/issues/1143)). The arbitrator's text
and layout readers dropped all three list items. Reading embedded PDF text
directly avoids this dependency. Two additional mocked storage tests fail
when the example bucket name is exported ([#1145](https://github.com/epam/badgerdoc/issues/1145)).
Those two passed in the clean run.

MinerU, PaddleOCR and DeepSeek recognized `#name` on a generated invoice.
The OpenRouter arbitration check used a local override. Neither OCR nor
arbitration is required for the proposed text-based PDF demo.
The [edit, accept, reload and revert checks](TASK-ARCHITECTURE.md#first-experiment--edit-one-repeated-placeholder)
remain feature acceptance tests.
