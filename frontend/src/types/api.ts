export type DocumentStatus =
  | 'processing'
  | 'ready'
  | 'failed'
  | 'deleted'

export interface DocumentResponse {
  document_id: string
  filename: string
  file_size: number
  status: DocumentStatus
  chunk_count: number | null
  created_at: string
  updated_at: string
  error_message: string | null
}

export interface HealthResponse {
  status: 'ok'
}

export interface QueryRequest {
  question: string
  document_ids?: string[] | null
}

export type CoordinateOrigin = 'TOPLEFT' | 'BOTTOMLEFT'

export interface BoundingBoxResponse {
  left: number
  top: number
  right: number
  bottom: number
  coord_origin: CoordinateOrigin
}

export interface SourceSpanResponse {
  item_ref: string
  item_label: string
  page_number: number
  bbox: BoundingBoxResponse
  charspan: [number, number] | null
}

export interface CitationResponse {
  source_id: string
  document_id: string
  chunk_id: string
  text: string
  pages: number[]
  spans: SourceSpanResponse[]
}

export interface ClaimResponse {
  text: string
  sources: CitationResponse[]
}

export type AnswerStatus =
  | 'answered'
  | 'partially_answered'
  | 'insufficient_evidence'
  | 'conflicting_evidence'

export interface QueryResponse {
  status: AnswerStatus
  claims: ClaimResponse[]
  unanswered_parts: string[]
}