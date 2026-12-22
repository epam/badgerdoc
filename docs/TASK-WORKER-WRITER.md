# Native PDF export

22 December 2026 · [Implementation plan](TASK-PLAN.md) ·
[Planning notes](TASK-PLANNING-NOTES.md) · [Acceptance gate](TASK-ACCEPTANCE.md)

## What the first experiment changed

I ran `pdf-edit-engine` 0.2.0 in an isolated environment against the
[synthetic form](../acceptance/pdf_edit/samples.py). I requested one batch
replacement of `#customer_name` with `Ada`. It returned a failed result but
still wrote a readable file. Both names in the first instruction survived.
The longer field became `Ada_full` and the page 2 field became `Ada`.
A file existing on disk could therefore hide both missed and unintended edits.

## Decisions and tradeoffs

- **ADR-001.** The [writer](../web/badgerdoc/pdf_edit/writer.py) clones the
  original with pypdf, preserves its PDF version and changes text operands
  in the page content streams. The existing page tree retains the graphics,
  links and interactive form. The copy stays in memory until verification
  succeeds. This costs memory proportional to the document and avoids
  writing sensitive intermediate files. The source remains untouched.
- **ADR-003 and ADR-006.** The [reader](../web/badgerdoc/pdf_edit/reader.py)
  uses pdfminer.six to pair text with fonts and positions. It maps each
  exact token to a conversion result by page and position, accounting for
  crop and rotation. The writer walks original glyph offsets once. A shorter
  first value cannot invalidate the offsets of later matches. A token split
  across fonts uses the starting font for the value and attached punctuation
  so the punctuation follows the new text.
- **ADR-004 and ADR-007.** The [download view](../web/badgerdoc/views/filled_pdf.py)
  resolves access and one completed review. The writer only receives source
  bytes, changed values and layouts. It never writes to the database. A
  separate read of the serialized bytes checks every changed value, baseline,
  available width and the surrounding text. A failure raises a safe error
  before the view sends any PDF bytes. Parser exceptions stay out of responses.

The web project now locks pypdf 7.4.2 and pdfminer.six 20260107. Regenerating
[the lockfile](../web/uv.lock) also picked up Pillow, which the existing
[project configuration](../web/pyproject.toml) already required.

## Assumptions and limits

The initial writer handles direct horizontal page text in single-byte fonts
or supported two-byte identity encodings. It requires the original font to
encode the new text and the result to fit the original field width. It
withholds the copy on ambiguous positions, unsupported encodings or missing
glyphs. A placeholder inside a shared form XObject requires a different
editing strategy because changing that object could affect other pages.
Native font fallback and line reflow remain future work.

## Local checks

I generated layouts with the conversion worker at 750 dpi and called
`export_pdf` on the synthetic files. The existing
[download readers](../acceptance/pdf_edit/outcomes.py) accepted the form
and 19-, 20- and 21-page ledgers. All eight rotation and crop combinations
and the three-page readiness sample preserved the expected text. Poppler
`pdftotext -layout` read `To: Ada, CC: Ada.` and `For: Ada.`. `pdfinfo`
reported a two-page PDF 1.7 with an AcroForm and 330 by 204 point pages.
The source and output share the PDF version. This required explicitly
copying the header after pypdf initially wrote PDF 1.3.

I also checked `Łukasz`, an overlong line, empty input, accented Latin
characters and PDF string delimiters. Unavailable glyphs and values wider
than the field failed safely. Returning the second original token and
raising an exception on page 2 in a separate Python process both withheld
the copy. The unmodified writer then produced a complete copy.
I exercised both a single `Tj` instruction and a fragmented `TJ` array.
I also checked that a missing layout, a failed layout and a displaced box
prevent export. The local log is
`.cache/implementation/evidence/worker-writer.log`.

Black, isort, mypy, Pylint and Bandit passed for
`web/badgerdoc/pdf_edit/`. The browser and stack checks are recorded
separately from these direct writer checks.

## M5 · Failed generation and atomic delivery

I ran the following local helper with headed Chrome 159.0.8154.113 using
the SPA build `index-BNWbf2v_.js` and writer digest `a44bbf0b8d68`.
Each case started in a fresh signed-in browser context and used **Upload**
to open a new copy of `form.pdf`.

```sh
uv run --quiet --isolated --no-project --no-env-file \
  --with-requirements acceptance/pdf_edit/requirements.txt \
  python -u .cache/implementation/m5.py
```

| Case | Document | Review | Observation |
| --- | ---: | ---: | --- |
| Missing glyph in `Łukasz` | 4107 | 29 | The original font could not encode the name. The exact value survived on both pages. |
| 104-character value | 4482 | 32 | The writer rejected the width. The entire value survived reload. The viewer compresses this long text at fit zoom. |
| Second occurrence left unchanged | 4992 | 39 | Both pages were written in memory. The reader detected the missed replacement on page 1. |
| Writer exception on page 2 | 5324 | 42 | Page 1 finished successfully. The writer stopped on the next page. |

For each injected fault, Playwright forwarded only the requested filled
download to a one-request Django WSGI server on loopback inside the running
web container. The server used the candidate build, authenticated request,
stored original and saved extraction. In that process only, the encoder
returned the original token bytes for the second page 1 match, or raised
an exception on page 2. Playwright relayed the actual HTTP response. No
application fault switch or persistent server change was needed.

All four failures returned HTTP 422 JSON naming the page and
`#customer_name`, with zero PDF bytes and zero download events. Each
original passed `cmp`. Retries after clearing the two injected faults and
reloading returned complete native copies on the same review IDs. The two
unsupported values continued to fail safely. Each review still had its
original two saved page records.

The local evidence directory is `.cache/implementation/evidence/`.
`M5.json` contains the response and server observations. I checked the
32 `M5-*.png` screenshots and matching accessibility snapshots. The two
retry files are `M5-partial-retry.pdf` and `M5-exception-retry.pdf`.
