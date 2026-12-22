import { useLayoutEffect, useRef, useState } from 'react'
import { ChevronDown, ChevronRight, Download } from 'lucide-react'
import { pdfWordStyle } from '@/components/collection-viewer/pdf-overlay'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { PdfLayout } from '@/shared/api/badgerdoc/types'
import type { PdfEdits } from '../hooks/use-pdf-edits'

function HtmlPage({ layout, pdf }: { layout: PdfLayout; pdf: PdfEdits }) {
  const sample = layout.words.find((word) => word.field) ?? layout.words[0]
  if (!sample) {
    return <p className="p-3 text-center text-xs text-muted-foreground">No text on this page</p>
  }

  // Keep the first field close to the user's normal text size. Large pages
  // scroll inside the HTML pane instead of squeezing the inputs down to fit.
  const [left, top, right, bottom] = sample.bbox
  const em = layout.rotation % 180 ? right - left : bottom - top
  return (
    <div
      className="relative mx-auto overflow-hidden [container-type:inline-size]"
      style={{
        aspectRatio: `${layout.width} / ${layout.height}`,
        width: `${Math.min(96, layout.width / em)}rem`,
      }}
    >
      {layout.words.map((word, index) => {
        const style = pdfWordStyle(layout, word)
        if (!word.field) {
          return (
            <span key={index} className="whitespace-pre leading-none" style={style}>
              {word.text}
            </span>
          )
        }

        return (
          <Input
            key={index}
            aria-label={word.text}
            title={word.text}
            autoComplete="off"
            spellCheck={false}
            disabled={pdf.saving || pdf.downloading}
            className="h-[1.55em] rounded-[0.2em] border-primary/40 bg-primary/5 px-[0.15em] py-0 leading-none"
            style={{ ...style, fontSize: `calc(${style.fontSize} * 0.9)` }}
            value={pdf.values[word.text] ?? word.text}
            onFocus={(event) => {
              if (event.currentTarget.value === word.text) event.currentTarget.select()
            }}
            onChange={(event) => pdf.edit(word.text, event.currentTarget.value)}
          />
        )
      })}
    </div>
  )
}

export function PdfFields({ pdf, currentPage }: { pdf: PdfEdits; currentPage: number }) {
  const [expanded, setExpanded] = useState(true)
  const layout = pdf.layouts[currentPage]
  const pane = useRef<HTMLDivElement>(null)

  useLayoutEffect(() => {
    const sheet = pane.current
    const first = sheet?.querySelector('input')
    if (!sheet || !first) return
    // The absolute anchors are the centers of the runs. Scroll just the HTML
    // pane to show labels on either side, without focusing or moving the image.
    sheet.scrollTop = first.offsetTop - sheet.clientHeight / 2
    sheet.scrollLeft = first.offsetLeft - sheet.clientWidth / 2
  }, [currentPage, pdf.ready])

  if (!pdf.ready) {
    const failed = Object.values(pdf.layouts).some((page) => page.status === 'failed')
    if (failed || pdf.error) {
      return (
        <p role="alert" className="border-b px-3 py-2 text-xs text-destructive">
          {pdf.error || 'PDF text conversion failed. Editing is unavailable.'}
        </p>
      )
    }
    if (!Object.values(pdf.layouts).some((page) => page.words?.some((word) => word.field))) {
      return null
    }
    return (
      <p role="status" className="border-b px-3 py-2 text-xs text-muted-foreground">
        Preparing PDF fields…
      </p>
    )
  }

  return (
    <section
      aria-label="PDF fields"
      className="flex max-h-[42%] shrink-0 flex-col border-b bg-card"
    >
      <div className="flex shrink-0 flex-wrap items-center gap-1 border-b bg-muted/30 px-2 py-1">
        <Button
          variant="ghost"
          size="xs"
          aria-expanded={expanded}
          aria-controls="pdf-html-page"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? <ChevronDown /> : <ChevronRight />}
          HTML · Page {currentPage}
        </Button>
        <div className="ml-auto flex flex-wrap items-center gap-1">
          {pdf.dirty && (
            <>
              <Button
                size="xs"
                variant="ghost"
                aria-label="Revert PDF edits"
                onClick={pdf.revert}
                disabled={pdf.saving}
              >
                Revert
              </Button>
              <Button
                size="xs"
                aria-label="Accept PDF edits"
                onClick={pdf.accept}
                disabled={pdf.saving}
              >
                {pdf.saving ? 'Saving…' : 'Accept'}
              </Button>
            </>
          )}
          <Button
            size="xs"
            variant="outline"
            aria-label="Download filled PDF"
            disabled={!pdf.canDownload}
            onClick={pdf.download}
          >
            <Download />
            {pdf.downloading ? 'Preparing…' : 'Download filled PDF'}
          </Button>
        </div>
      </div>
      {pdf.error && (
        <p role="alert" className="px-3 py-2 text-xs text-destructive">
          {pdf.error}
        </p>
      )}
      <div
        ref={pane}
        id="pdf-html-page"
        key={currentPage}
        hidden={!expanded}
        className="overflow-auto"
      >
        {layout && <HtmlPage pdf={pdf} layout={layout} />}
      </div>
    </section>
  )
}
