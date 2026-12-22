# One borrower on two pages

[Original loan form](assets/pdf-editing/equipment-loan.pdf) ·
[Filled copy](assets/pdf-editing/equipment-loan-filled.pdf) ·
[Design decisions](TASK-CLARIFICATIONS.md) · [Test results](TASK-IMPLEMENTATION.md)

The loan form and return slip both use `#borrower_name`. These captioned
recordings use a synthetic PDF in the Badgerdoc workspace. The upper pane
shows the draft. The preview below shows the last accepted version, or the
original until the first acceptance.

| Recording | What to look for |
| --- | --- |
| [Enter one name for both pages · 14 s](assets/pdf-editing/one-name.mp4) | Enter **Nora Shah** on the loan form. The return slip already has her name. **Accept** updates both previews together. |
| [Revert and download · 15 s](assets/pdf-editing/accepted-copy.mp4) | A new draft disables the filled download. **Revert** restores Nora Shah. In the downloaded PDF, search finds both occurrences and the initials field accepts **NS**. |
| [When a font lacks a letter · 13 s](assets/pdf-editing/blocked-export.mp4) | Accept **Łucja Nowak**. The original font cannot encode **Ł**. Download stops before sending any PDF bytes. Reopening the review confirmed the spelling was intact. |

| Draft on the loan form | Accepted return slip |
| --- | --- |
| ![Nora Shah is in the HTML field. The preview still shows the placeholder and the filled download is disabled.](assets/pdf-editing/draft.png) | ![Page 2 shows Nora Shah in both the field and the preview. Download filled PDF is enabled.](assets/pdf-editing/return-slip.png) |

| Search in the downloaded PDF | Blocked export |
| --- | --- |
| ![Firefox finds Nora Shah on both pages. NS was typed into the first initials field after download.](assets/pdf-editing/filled-copy.png) | ![The page 1 font error names the borrower field. Łucja Nowak remains visible in both panes.](assets/pdf-editing/blocked-export.png) |

## Review notes

- The [filled copy](assets/pdf-editing/equipment-loan-filled.pdf) is the
  actual download before entering initials. Both PDF pages retain their
  vector rules, links and form fields. The original download matched the
  uploaded file byte for byte.
- During one fresh upload the first page showed a thumbnail and an editable
  field while the main preview stayed blank. Changing pages restored it.
  A repeat upload displayed both. The cause is unconfirmed.
  Track first-page rendering separately from [layout readiness](TASK-IMPLEMENTATION.md#headed-playwright-results).
- Older PDFs need [position backfill that preserves existing renditions](TASK-CLARIFICATIONS.md#follow-up-prs).
  Scans need verified OCR positions and a separate export design. Font
  fallback needs a fit check so substitutions cannot overlap adjacent text.
