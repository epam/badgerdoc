import type { BadgerDocExtractionPage, PdfLayout } from '@/shared/api/badgerdoc/types'

export type PdfValues = Record<string, string>
export type PdfLayouts = Record<number, PdfLayout>

export function completeLayout(layouts: PdfLayouts | null | undefined, total: number) {
  if (!layouts || total < 1 || Object.keys(layouts).length !== total) return false
  for (let page = 1; page <= total; page++) {
    if (layouts[page]?.status !== 'ready' || !Array.isArray(layouts[page].words)) return false
  }
  return true
}

/** Stable block IDs belong to the source line, independent of the replacement. */
export function pdfReviewPage(page: number, layout: PdfLayout, values: PdfValues) {
  const root = document.createElement('div')
  root.className = 'ocr_page'
  root.id = `page_${page}`
  root.title = 'bbox 0 0 1000 1000'
  let block: HTMLDivElement | undefined
  let bounds: number[] = []
  for (const word of layout.words) {
    const id = `block_${page}_${word.line}`
    const box = word.bbox.map((x, i) =>
      Math.round((1000 * x) / (i % 2 ? layout.height : layout.width))
    )
    if (!block || block.id !== id) {
      block = document.createElement('div')
      block.className = 'ocr_carea'
      block.id = id
      bounds = box
      root.append(block)
    } else {
      bounds = bounds.map((x, i) => (i < 2 ? Math.min(x, box[i]) : Math.max(x, box[i])))
    }
    block.title = 'bbox ' + bounds.join(' ')
    const span = document.createElement('span')
    span.className = 'ocrx_word'
    span.title = 'bbox ' + box.join(' ')
    if (word.field) span.dataset.pdfField = word.text
    span.textContent = word.field ? (values[word.text] ?? word.text) : word.text
    if (word.space) block.append(' ')
    block.append(span)
  }
  return root.outerHTML
}

/** Read the entire snapshot before exposing any of it to the viewer. */
export function readPdfValues(layouts: PdfLayouts, pages: BadgerDocExtractionPage[]) {
  const values: PdfValues = {}
  const seen = new Set<number>()
  const invalid = new Error('Incomplete PDF review. Reload to retry.')
  for (const { page_number: number, content } of pages) {
    if (!content || !layouts[number] || seen.has(number)) throw invalid
    seen.add(number)
    const template = document.createElement('template')
    template.innerHTML = content
    const fields = template.content.querySelectorAll<HTMLElement>('span[data-pdf-field]')
    const expected = layouts[number].words.filter((word) => word.field)
    if (fields.length !== expected.length) throw invalid
    fields.forEach((field, i) => {
      const name = expected[i].text
      const value = field.textContent ?? ''
      if (field.dataset.pdfField !== name || (name in values && values[name] !== value))
        throw invalid
      values[name] = value
    })
  }
  if (seen.size !== Object.keys(layouts).length) throw invalid
  return Object.fromEntries(Object.entries(values).filter(([name, value]) => name !== value))
}
