/**
 * Real Documents Adapter
 *
 * Fetches document data from BadgerDoc API.
 */

import type { DocumentsAdapter, DocumentsListParams, DocumentsListResponse } from '../types'
import type { Document } from '@/shared/types/api'
import { apiClient } from '../../client'
import { badgerDocClient } from '../../badgerdoc/client'
import type {
  BadgerDocDocument,
  BadgerDocDocumentsResponse,
  PageSource,
  PdfLayout,
} from '../../badgerdoc/types'
import { transformBadgerDocDocument } from '../../badgerdoc'
import { logger } from '@/shared/logger'

function toDocumentsListResponse(response: BadgerDocDocumentsResponse): DocumentsListResponse {
  return {
    count: response.count,
    next: response.next,
    previous: response.previous,
    results: response.results.map((document) => transformBadgerDocDocument(document)),
  }
}

async function getBadgerDocDocument(id: string | number): Promise<BadgerDocDocument> {
  const response = await badgerDocClient.get<BadgerDocDocument>(`/document/${id}/`)
  return response.data
}

async function fetchDziPages(id: string): Promise<string[]> {
  try {
    const response = await badgerDocClient.get<string[]>(`/document/${id}/dzi/`)
    return response.data ?? []
  } catch (error) {
    logger.warn('Failed to fetch DZI page list, will try PNG fallback', error)
    return []
  }
}

async function fetchPngRenditionPages(id: string): Promise<PageSource[]> {
  const response = await badgerDocClient.get<BadgerDocDocument[]>(`/document/${id}/renditions/`)
  const renditions = response.data ?? []
  return renditions
    .filter((doc) => Boolean(doc.file))
    .sort((a, b) => {
      const pageA = Number(a.metadata?.page)
      const pageB = Number(b.metadata?.page)
      const hasValidPageA = Number.isFinite(pageA)
      const hasValidPageB = Number.isFinite(pageB)
      if (!hasValidPageA && !hasValidPageB) {
        return 0
      }
      if (!hasValidPageA) {
        return 1
      }
      if (!hasValidPageB) {
        return -1
      }
      return pageA - pageB
    })
    .map((doc) => ({ type: 'image', url: doc.file }))
}

export const realDocumentsAdapter: DocumentsAdapter = {
  list: async (params?: DocumentsListParams): Promise<DocumentsListResponse> => {
    const response = await badgerDocClient.get<BadgerDocDocumentsResponse>('/documents/', {
      params,
    })
    return toDocumentsListResponse(response.data)
  },

  /**
   * Get document by ID from BadgerDoc
   */
  getById: async (id: string): Promise<Document> => {
    const bdDoc = await getBadgerDocDocument(id)
    return transformBadgerDocDocument(bdDoc)
  },

  updateById: async (id: string, tags: string[], metadata: string): Promise<Document> => {
    const formData = new FormData()

    formData.append('tags', JSON.stringify(tags))
    formData.append('metadata', metadata)

    const response = await badgerDocClient.patch<BadgerDocDocument>(`/document/${id}/`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    const bdDoc = response.data
    return transformBadgerDocDocument(bdDoc)
  },

  /**
   * Returns viewer page sources. Tiled (DZI) sources are primary; if the API
   * returns no DZI assets, PNG renditions are returned as a static fallback so
   * the document is still viewable read-only.
   */
  getPagesById: async (id: string, totalPages = 1): Promise<PageSource[]> => {
    const dziUrls = await fetchDziPages(id)
    // Tiles can finish out of order. Never index a sparse DZI list by page.
    if (dziUrls.length >= totalPages) {
      return dziUrls.map((url) => ({ type: 'dzi', url }))
    }
    return fetchPngRenditionPages(id)
  },

  getPngPagesById: (id: string): Promise<PageSource[]> => fetchPngRenditionPages(id),

  async getPdfLayouts(id) {
    const { data } = await badgerDocClient.get<BadgerDocDocument[]>(`/document/${id}/renditions/`)
    const layouts: Record<number, PdfLayout> = {}
    for (const { metadata } of data) {
      const page = Number(metadata?.page)
      const layout = metadata?.pdf_layout as PdfLayout | undefined
      if (Number.isInteger(page) && page > 0 && layout && layouts[page]?.status !== 'failed') {
        layouts[page] = layout
      }
    }
    // Older conversions have images only. Keep them viewable without polling.
    return data.length && !Object.keys(layouts).length ? null : layouts
  },

  async downloadFilledPdf(id, extractionId) {
    const { data, status } = await badgerDocClient.get<Blob>(
      `/document/${id}/extraction/${extractionId}/filled.pdf`,
      { responseType: 'blob', validateStatus: (code) => code === 200 || code === 422 }
    )
    if (status === 422) {
      const { error } = JSON.parse(await data.text())
      throw new Error(error)
    }
    if (!data.size || data.type !== 'application/pdf') throw new Error('Filled PDF unavailable.')
    return data
  },

  approve: async (id: string): Promise<Document> => {
    const response = await apiClient.post<Document>(`/documents/${id}/approve`)
    return response.data
  },

  decline: async (id: string, reason?: string): Promise<Document> => {
    const response = await apiClient.post<Document>(`/documents/${id}/decline`, { reason })
    return response.data
  },
}
