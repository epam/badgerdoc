import { useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useAuth } from '@/core/auth/hooks'
import { getApiAdapter } from '@/shared/api/adapters/factory'
import { PDF_EDIT_TAG } from '@/shared/api/badgerdoc/types'
import type { Document } from '@/shared/types/api'
import {
  completeLayout,
  pdfReviewPage,
  readPdfValues,
  type PdfLayouts,
  type PdfValues,
} from '../helpers/pdf-review'

const noLayouts: PdfLayouts = {}
const noValues: PdfValues = {}

function restoreDraft(key: string): PdfValues {
  try {
    const data = JSON.parse(sessionStorage.getItem(key) ?? '{}')
    if (
      Object.entries(data).every(
        ([name, value]) => name.startsWith('#') && typeof value === 'string'
      )
    )
      return data
  } catch {
    // Invalid browser state must never complete an extraction.
  }
  return {}
}

function downloadCopy(blob: Blob, title: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = title.replace(/\.pdf$/i, '') + '-filled.pdf'
  link.click()
  URL.revokeObjectURL(link.href)
}

interface PdfEditParams {
  documentId: string
  document: Document
}

export type PdfEdits = ReturnType<typeof usePdfEdits>

/** The viewer is keyed by document. Only unsaved values survive a remount. */
export function usePdfEdits({ documentId, document }: PdfEditParams) {
  const { documents, extractions } = getApiAdapter()
  const { user } = useAuth()
  const client = useQueryClient()
  const total = Number(document.metadata.total_pages) || 0
  const isPdf = document.extension?.toLowerCase() === 'pdf'
  const layoutQuery = useQuery({
    queryKey: ['pdf-layout', documentId, total],
    queryFn: () => documents.getPdfLayouts(documentId),
    enabled: isPdf && total > 0,
    refetchInterval: ({ state: { data } }) => (data && !completeLayout(data, total) ? 2500 : false),
  })
  const layouts = layoutQuery.data ?? noLayouts
  const editable =
    completeLayout(layouts, total) &&
    Object.values(layouts).some((layout) => layout.words.some((word) => word.field))
  const key = [PDF_EDIT_TAG, user?.id, documentId]
  const storageKey = key.join(':')
  const review = useQuery({
    queryKey: key,
    enabled: editable && !!user,
    gcTime: 0,
    staleTime: Infinity,
    queryFn: async () => {
      const id = await extractions.getAcceptedPdfId(documentId)
      const accepted =
        id === null ? {} : readPdfValues(layouts, await extractions.getPagesByExtractionId(id))
      return { id, accepted, draft: restoreDraft(storageKey) }
    },
  })
  const ready = editable && review.isSuccess
  const acceptedValues = review.data?.accepted ?? noValues
  const [changes, setChanges] = useState<PdfValues>()
  const draft = changes ?? review.data?.draft ?? {}
  const values = { ...acceptedValues, ...draft }
  const dirty = Object.keys(draft).length > 0
  const [saving, setSaving] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState<string>()
  const canDownload = ready && !!review.data?.id && !dirty && !saving && !downloading
  const pending = useRef<Promise<number> | null>(null)

  function startDraft() {
    if (pending.current) return pending.current
    const opening = extractions
      .createExtraction({
        documentId,
        tags: [PDF_EDIT_TAG],
        status: 'Started',
      })
      .then(({ id }) => Number(id))
    pending.current = opening
    void opening.catch(() => {
      if (pending.current !== opening) return
      pending.current = null
      setError('Failed to start PDF review. Retry with Accept PDF edits.')
    })
    return opening
  }

  function revert() {
    pending.current = null
    setChanges({})
    setError(undefined)
    try {
      sessionStorage.removeItem(storageKey)
    } catch {
      setError('Browser storage is unavailable. Check your edits after reloading.')
    }
  }

  function edit(name: string, value: string) {
    if (!ready || saving || downloading) return
    const next = { ...draft, [name]: value }
    if (value === (acceptedValues[name] ?? name)) delete next[name]
    if (!Object.keys(next).length) return revert()
    setChanges(next)
    setError(undefined)
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(next))
    } catch {
      setError('Draft unavailable after reload. Accept your edits before leaving.')
    }
    void startDraft()
  }

  async function accept() {
    if (!ready || !dirty || saving) return
    setError(undefined)
    setSaving(true)
    try {
      const id = await startDraft()
      // A retry can find pages persisted before a failed write or a lost response.
      const saved = await extractions.getPagesByExtractionId(id)
      const existing = new Map(saved.map((row) => [row.page_number, row.content]))
      for (let pageNumber = 1; pageNumber <= total; pageNumber++) {
        const content = pdfReviewPage(pageNumber, layouts[pageNumber], values)
        if (existing.get(pageNumber) === content) continue
        const write = existing.has(pageNumber)
          ? extractions.updateExtractionPage
          : extractions.createExtractionPage
        await write({ extractionId: id, pageNumber, content })
      }
      await extractions.updateExtraction({ extractionId: id, status: 'Completed' })
      const accepted = Object.fromEntries(
        Object.entries(values).filter(([name, value]) => value !== name)
      )
      client.setQueryData(key, { id, accepted, draft: {} })
      revert()
    } catch {
      setError('Failed to save PDF edits. Your draft is available. Retry or revert.')
    } finally {
      setSaving(false)
    }
  }

  async function download() {
    if (!canDownload || !review.data?.id) return
    setDownloading(true)
    setError(undefined)
    try {
      const blob = await documents.downloadFilledPdf(documentId, review.data.id)
      downloadCopy(blob, document.title)
    } catch (reason) {
      const detail = reason instanceof Error ? reason.message : ''
      setError(`Download failed. ${detail} Accepted edits are saved. Retry the download.`)
    } finally {
      setDownloading(false)
    }
  }

  return {
    layouts,
    ready,
    values,
    acceptedValues,
    dirty,
    saving,
    downloading,
    canDownload,
    error:
      error ??
      (review.isError || layoutQuery.isError
        ? 'Failed to load PDF edits. Reload to retry.'
        : undefined),
    edit,
    accept,
    revert,
    download,
  }
}
