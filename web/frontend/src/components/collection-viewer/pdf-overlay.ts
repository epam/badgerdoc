import type { PdfLayout, PdfWord } from '@/shared/api/badgerdoc/types'

// The worker measures boxes on the rendered page, after cropping and rotation.
// Center each horizontal run on that box, then rotate it about its center.
function runSize({ rotation }: PdfLayout, { bbox: [left, top, right, bottom] }: PdfWord) {
  const sideways = rotation === 90 || rotation === 270
  return {
    width: sideways ? bottom - top : right - left,
    em: sideways ? right - left : bottom - top,
  }
}

export function pdfWordStyle(layout: PdfLayout, word: PdfWord) {
  const [left, top, right, bottom] = word.bbox
  const { width, em } = runSize(layout, word)
  return {
    position: 'absolute' as const,
    left: `${((left + right) * 50) / layout.width}%`,
    top: `${((top + bottom) * 50) / layout.height}%`,
    width: `${(width * 100) / layout.width}%`,
    fontSize: `${(em * 100) / layout.width}cqw`,
    fontFamily: 'Arial, sans-serif',
    transform: `translate(-50%, -50%) rotate(${layout.rotation}deg)`,
  }
}

// Use a single transparent OSD overlay per page. Its contents scale with the
// page and leave pointer input to the viewer and the OCR boxes above it.
export function createPdfOverlay(layout: PdfLayout, values: Record<string, string>) {
  const layer = document.createElement('div')
  layer.className = 'pointer-events-none text-black [container-type:inline-size]'

  for (const word of layout.words) {
    const value = values[word.text]
    if (!word.field || value === undefined || value === word.text) continue

    // Underscores and antialiased edges can extend beyond the font's nominal
    // box. Keep the extra cover along the line small to preserve punctuation.
    const mask = document.createElement('div')
    mask.className = 'bg-white leading-[1.34] h-[1.34em] shadow-[0_0_0_0.025em_white]'
    Object.assign(mask.style, pdfWordStyle(layout, word))
    const label = document.createElement('span')
    label.className = 'block whitespace-pre origin-left'
    label.textContent = value
    const { width, em } = runSize(layout, word)
    if (value.length * em > width) {
      const context = document.createElement('canvas').getContext('2d')
      if (context) {
        context.font = `${em}px Arial, sans-serif`
        const measured = context.measureText(value).width
        if (measured > width) label.style.transform = `scaleX(${width / measured})`
      }
    }
    mask.appendChild(label)
    layer.appendChild(mask)
  }
  return layer.childElementCount ? layer : null
}
