import { delay } from 'msw'
import { ExtractionsAdapter } from '@/shared/api/adapters/types'
import {
  createExtractionMock,
  extractionMock,
  extractionPageMock,
  extractionPageMocksByNumber,
} from '@/mocks/data/extractions'
import { BadgerDocExtraction, BadgerDocExtractionPage } from '@/shared/api/badgerdoc'

export const mockExtractionsAdapter: ExtractionsAdapter = {
  getAcceptedPdfId: async () => null,
  getPagesByExtractionId: async () => [],
  getLatestExtraction: async (
    _documentId: string,
    _tags?: string
  ): Promise<BadgerDocExtractionPage[]> => {
    void delay(200)
    return extractionMock
  },
  createExtraction: async (): Promise<BadgerDocExtraction> => {
    void delay(200)
    return createExtractionMock
  },
  createExtractionPage: async (): Promise<BadgerDocExtractionPage> => {
    void delay(200)
    return extractionPageMock
  },
  updateExtractionPage: async (params): Promise<BadgerDocExtractionPage> => {
    void delay(200)
    return {
      ...extractionPageMock,
      page_number: params.pageNumber,
      content:
        params.content ||
        extractionPageMocksByNumber[params.pageNumber] ||
        extractionPageMock.content,
    }
  },
  updateExtraction: async (): Promise<BadgerDocExtraction> => {
    void delay(200)
    return createExtractionMock
  },
}
