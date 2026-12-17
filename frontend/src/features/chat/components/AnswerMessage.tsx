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
  answer: QueryResponse
  documentNames: Record<string, string>
  onCitationClick: (target: CitationTarget) => void
}

export function AnswerMessage({
  answer,
  documentNames,
  onCitationClick,
}: AnswerMessageProps) {
  function getFilename(source: CitationResponse): string {
    return documentNames[source.document_id] ?? 'Document'
  }

  return (
    <article className="flex items-start gap-3">
      <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-accent text-primary">
        <Sparkles className="size-5" />
      </div>

      <div className="min-w-0 flex-1 space-y-4">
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
            <p className="whitespace-pre-wrap wrap-break-word text-sm leading-7">
              {claim.text}
            </p>

            {claim.sources.map((source, sourceIndex) => {
              const filename = getFilename(source)

              return (
                <div
                  key={`${source.chunk_id}-${sourceIndex}`}
                  className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs"
                >
                  <FileText className="size-3.5 shrink-0 text-muted-foreground" />

                  <span className="wrap-break-word text-muted-foreground">
                    {filename}
                  </span>

                  {source.pages.map(pageNumber => (
                    <button
                      key={pageNumber}
                      type="button"
                      aria-label={`Open ${filename}, page ${pageNumber}`}
                      onClick={() =>
                        onCitationClick({
                          source,
                          filename,
                          pageNumber,
                        })
                      }
                      className="rounded-sm font-medium text-primary underline decoration-primary/40 underline-offset-2 hover:decoration-primary"
                    >
                      Page {pageNumber}
                    </button>
                  ))}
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