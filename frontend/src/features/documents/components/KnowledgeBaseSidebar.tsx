import type { ReactNode } from 'react'
import { DocumentScopeControls } from './DocumentScopeControls'
import type { DocumentSelection } from '../hooks/useDocumentSelection'
import { formatFileSize } from '@/lib/format'

import {
  FileText,
  LoaderCircle,
  CircleAlert,
  X,
} from 'lucide-react'

import type { DocumentResponse } from '@/types/api'

interface KnowledgeBaseSidebarProps {
  documents: DocumentResponse[]
  uploadZone?: ReactNode
  uploadErrors: string[]
  selection: DocumentSelection
  onDismissFailure: (document: DocumentResponse) => void
  isRemoving: boolean
}


export function KnowledgeBaseSidebar({
  documents,
  uploadZone,
  uploadErrors,
  selection,
  onDismissFailure,
  isRemoving,
}: KnowledgeBaseSidebarProps) {

  const readyDocuments = documents.filter(
    (document) => document.status === 'ready',
  )

  const processingDocuments = documents.filter(
    (document) => document.status === 'processing',
  )

  const failedDocuments = documents.filter(
  document => document.status === 'failed',
  )

  const hasDocuments =
    readyDocuments.length + processingDocuments.length > 0


  return (
    <div className="space-y-4 p-4">
      <div className="space-y-1">
        <h2 className="text-sm font-semibold">
          Knowledge base
        </h2>

        <p className="text-xs text-muted-foreground">
          {hasDocuments
            ? `${readyDocuments.length} searchable documents`
            : 'No documents yet'}
        </p>
      </div>

    {uploadZone}
    {readyDocuments.length > 0 && (
    <DocumentScopeControls selection={selection} />
    )}

    {!hasDocuments && (
        <div className="space-y-2 rounded-lg border bg-workspace p-3">
        <FileText className="size-4 text-muted-foreground" />

        <p className="text-xs font-medium">
            Your PDFs will appear here
        </p>

        <p className="text-xs leading-relaxed text-muted-foreground">
            Once indexed, they can be selected as sources
            for your questions.
        </p>
        </div>
    )}

      <ul className="space-y-1">
        {readyDocuments.map((document) => (
          <li
            key={document.document_id}
            className="flex items-center gap-3 rounded-lg p-2 hover:bg-accent/50"
          >
            <input
            type="checkbox"
            aria-label={`Select ${document.filename}`}
            checked={selection.selectedIds.includes(document.document_id)}
            onChange={() =>
                selection.toggleDocument(document.document_id)
            }
            className="size-4 shrink-0 cursor-pointer accent-primary"
            />

            <FileText className="size-4 shrink-0 text-primary" />

            <div className="min-w-0 flex-1">
              <p
                title={document.filename}
                className="truncate text-xs font-medium"
              >
                {document.filename}
              </p>

              <p className="text-xs text-muted-foreground">
                {formatFileSize(document.file_size)}
              </p>
            </div>
          </li>
        ))}

        {processingDocuments.map((document) => (
          <li
            key={document.document_id}
            className="flex items-center gap-3 rounded-lg p-2"
            role="status"
          >
            <LoaderCircle className="size-4 shrink-0 animate-spin text-primary" />

            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-medium">
                {document.filename}
              </p>

              <p className="text-xs text-muted-foreground">
                Indexing...
              </p>
            </div>
          </li>
        ))}
      </ul>
        {readyDocuments.length > 0 && (
        <p className="text-xs text-muted-foreground">
            {selection.selectedIds.length} documents included in search
        </p>
        )}
      {uploadErrors.map((error, index) => (
        <div
          key={`${error}-${index}`}
          role="alert"
          className="rounded-lg bg-destructive/10 p-3 text-xs text-destructive"
        >
          {error}
        </div>
      ))}

      {failedDocuments.map((document) => (
        <div
          key={document.document_id}
          role="alert"
          className="flex items-start gap-2 rounded-lg bg-destructive/10 p-3 text-xs text-destructive"
        >
          <CircleAlert className="size-4 shrink-0" />

          <div className="min-w-0 flex-1 space-y-1 break-words">
            <p className="font-medium">
              Couldn't index document
            </p>

            <p>{document.filename}</p>

            <p>
              {document.error_message ??
                'Please check the file and try again.'}
            </p>
          </div>

          <button
            type="button"
            aria-label={`Dismiss and remove failed file ${document.filename}`}
            disabled={isRemoving}
            onClick={() => onDismissFailure(document)}
            className="disabled:opacity-50"
            >
            <X className="size-3" />
          </button>
        </div>
      ))}
    </div>
  )
}