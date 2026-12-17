import { CircleAlert, LoaderCircle, X } from 'lucide-react'
import type { DocumentResponse } from '@/types/api'

interface DocumentFeedbackProps {
  documents: DocumentResponse[]
  uploadErrors: string[]
  isRemoving: boolean
  onDismissFailure: (document: DocumentResponse) => void
}

export function DocumentFeedback({
  documents,
  uploadErrors,
  isRemoving,
  onDismissFailure,
}: DocumentFeedbackProps) {
  return (
    <div className="space-y-2 wrap-anywhere empty:hidden">
      {documents.filter(item => item.status === 'processing').map(document => (
        <div key={document.document_id} role="status" className="flex items-center gap-2 rounded-lg bg-accent/50 p-3 text-xs">
          <LoaderCircle className="size-4 shrink-0 animate-spin text-primary" />
          <span className="truncate" title={document.filename}>Indexing {document.filename}</span>
        </div>
      ))}
      {uploadErrors.map((error, index) => (
        <p key={index} role="alert" className="rounded-lg bg-destructive/10 p-3 text-xs text-destructive">
          {error}
        </p>
      ))}
      {documents.filter(item => item.status === 'failed').map(document => (
        <div key={document.document_id} role="alert" className="flex items-start gap-2 rounded-lg bg-destructive/10 p-3 text-xs text-destructive">
          <CircleAlert className="size-4 shrink-0" />
          <div className="min-w-0 flex-1 space-y-1">
            <p className="font-medium">Couldn't index {document.filename}</p>
            <p>{document.error_message ?? 'Please check the file and try again.'}</p>
          </div>
          <button
            type="button"
            aria-label={`Dismiss and remove failed file ${document.filename}`}
            disabled={isRemoving}
            onClick={() => onDismissFailure(document)}
            className="-m-1.5 rounded-md p-1.5 hover:bg-destructive/10 disabled:opacity-50"
          >
            <X className="size-4" />
          </button>
        </div>
      ))}
    </div>
  )
}
