import {
  Sparkles,
  FileText,
  CircleAlert,
  Search,
  GitCompare,
} from 'lucide-react'

import type {
  CitationResponse,
  QueryResponse,
} from '@/types/api'

import type { CitationTarget } from '../types'

interface AnswerMessageProps {
  turnId: string
  activeCitation: CitationTarget | null
  answer: QueryResponse
  documentNames: Record<string, string>
  onCitationClick: (target: CitationTarget) => void
}

type PageCitation = Pick<CitationTarget, 'source' | 'sourceIndex'>

function groupCitations(sources: CitationResponse[]) {
  const documents = new Map<string, Map<number, PageCitation>>()

  sources.forEach((source, sourceIndex) => {
    let pages = documents.get(source.document_id)
    if (!pages) {
      pages = new Map()
      documents.set(source.document_id, pages)
    }

    for (const page of source.pages) {
      const existing = pages.get(page)
      if (!existing) {
        pages.set(page, { source, sourceIndex })
        continue
      }

      existing.source = {
        ...existing.source,
        spans: [
          ...existing.source.spans,
          ...source.spans.filter(span => span.page_number === page),
        ],
      }
    }
  })

  return Array.from(documents, ([documentId, pages]) => ({
    documentId,
    pages: Array.from(pages).sort(([a], [b]) => a - b),
  }))
}

export function AnswerMessage({
  turnId,
  activeCitation,
  answer,
  documentNames,
  onCitationClick,
}: AnswerMessageProps) {
  return (
    <article className="flex items-start gap-2 sm:gap-3">
      <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-accent text-primary">
        <Sparkles className="size-5" />
      </div>

      <div className="min-w-0 flex-1 space-y-4 wrap-anywhere">
        <p className="text-sm font-semibold">
          Document Assistant
        </p>

        {answer.status === 'partially_answered' && (
          <div className="flex items-center gap-2 text-xs font-medium text-warning">
            <CircleAlert className="size-4 shrink-0" />
            Partially answered
          </div>
        )}

        {answer.status === 'conflicting_evidence' && (
          <div className="space-y-2 rounded-lg border border-warning/20 bg-warning/5 p-3 text-sm">
            <p className="flex items-center gap-2 font-medium text-warning">
              <GitCompare className="size-4 shrink-0" />
              Conflicting evidence
            </p>

            <p className="text-xs text-muted-foreground">
              The available sources contain conflicting
              information. Review the citations below.
            </p>
          </div>
        )}

        {answer.status === 'insufficient_evidence' && (
          <div className="flex items-start gap-2 text-sm leading-relaxed">
            <Search className="mt-1 size-4 shrink-0 text-muted-foreground" />

            <p>
              The selected documents do not provide
              enough evidence to answer your question.
            </p>
          </div>
        )}

        {answer.claims.map((claim, index) => (
          <div key={index} className="space-y-2">
            <p className="whitespace-pre-wrap wrap-anywhere text-sm leading-relaxed">
              {claim.text}
            </p>

            {groupCitations(claim.sources).map(({ documentId, pages }) => {
              const filename = documentNames[documentId] ?? 'Document'
              const isActiveDocument =
                activeCitation?.turnId === turnId &&
                activeCitation.claimIndex === index &&
                activeCitation.source.document_id === documentId

              return (
                <div
                  key={documentId}
                  className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs"
                >
                  <span className="flex min-w-0 max-w-full items-center gap-1.5 text-muted-foreground">
                    <FileText className="size-3.5 shrink-0" />
                    <span className="truncate" title={filename}>{filename}</span>
                  </span>

                  <span className="flex min-w-0 flex-wrap gap-x-1 leading-6 text-muted-foreground">
                    {pages.map(([pageNumber, { source, sourceIndex }], pageIndex) => (
                      <span key={pageNumber} className="whitespace-nowrap">
                        <button
                          type="button"
                          aria-current={isActiveDocument && activeCitation.pageNumber === pageNumber ? 'true' : undefined}
                          aria-label={`Open ${filename}, page ${pageNumber}`}
                          onClick={() => onCitationClick({
                            turnId,
                            claimIndex: index,
                            sourceIndex,
                            source,
                            filename,
                            pageNumber,
                          })}
                          className="rounded-sm font-medium text-primary underline decoration-primary/40 underline-offset-2 [text-decoration-skip-ink:none] hover:decoration-primary aria-current:font-semibold aria-current:decoration-primary aria-current:decoration-2"
                        >
                          Page {pageNumber}
                        </button>
                        {pageIndex < pages.length - 1 && ','}
                      </span>
                    ))}
                  </span>
                </div>
              )
            })}
          </div>
        ))}

        {answer.unanswered_parts.length > 0 && (
          <section className="space-y-2 border-t pt-4">
            <h3 className="text-xs font-semibold">
              Unanswered parts
            </h3>

            <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-muted-foreground">
              {answer.unanswered_parts.map((part, index) => (
                <li key={index}>{part}</li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </article>
  )
}