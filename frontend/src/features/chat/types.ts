import type {
  CitationResponse,
  QueryResponse,
} from '@/types/api'

interface ChatTurnBase {
  id: string
  question: string
  documentIds: string[] | null
  documentNames: Record<string, string>
}

export type ChatTurn = ChatTurnBase & (
  | {
      status: 'pending'
    }
  | {
      status: 'success'
      answer: QueryResponse
    }
  | {
      status: 'error'
      error: string
    }
)

export interface CitationTarget {
  turnId: string
  claimIndex: number
  sourceIndex: number
  source: CitationResponse
  filename: string
  pageNumber: number
}