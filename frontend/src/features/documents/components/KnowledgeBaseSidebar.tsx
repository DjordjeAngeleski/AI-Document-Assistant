import type { ReactNode } from 'react'
import { FileText } from 'lucide-react'

import { formatFileSize } from '@/lib/format'
import type { DocumentResponse } from '@/types/api'
import { DocumentScopeControls } from './DocumentScopeControls'
import type { DocumentSelection } from '../hooks/useDocumentSelection'

interface KnowledgeBaseSidebarProps {
  documents: DocumentResponse[]
  uploadZone?: ReactNode
  feedback: ReactNode
  selection: DocumentSelection
}

export function KnowledgeBaseSidebar({
  documents,
  uploadZone,
  feedback,
  selection,
}: KnowledgeBaseSidebarProps) {
  const { readyCount, selectedIds } = selection

  return (
    <div className="flex h-full flex-col gap-4 overflow-y-auto overscroll-contain p-4">
      <div className="space-y-1">
        <h2 className="text-sm font-semibold">Knowledge base</h2>
        <p className="text-xs text-muted-foreground">
          {uploadZone
            ? `${readyCount} searchable document${readyCount === 1 ? '' : 's'}`
            : 'No documents yet'}
        </p>
      </div>
      {uploadZone}
      {readyCount > 0 && <DocumentScopeControls selection={selection} />}

      <div className="-mx-1 min-h-24 flex-1 space-y-3 overflow-y-auto overscroll-contain px-1">
        {feedback}
        {!uploadZone && (
          <div className="space-y-2 rounded-lg border bg-workspace p-3">
            <FileText className="size-4 text-muted-foreground" />
            <p className="text-xs font-medium">Your PDFs will appear here</p>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Once indexed, they can be selected as sources for your questions.
            </p>
          </div>
        )}
        <ul className="space-y-1">
          {documents.filter(item => item.status === 'ready').map(document => (
            <li key={document.document_id}>
              <label className="flex cursor-pointer items-center gap-2.5 rounded-lg p-2 transition-colors hover:bg-muted focus-within:ring-2 focus-within:ring-inset focus-within:ring-primary has-checked:bg-accent/50 has-checked:hover:bg-accent">
                <input
                  type="checkbox"
                  aria-label={`Select ${document.filename}`}
                  checked={selectedIds.includes(document.document_id)}
                  onChange={() => selection.toggleDocument(document.document_id)}
                  className="peer size-4 shrink-0 cursor-pointer accent-primary"
                />
                <FileText className="size-4 shrink-0 text-primary" />
                <span className="min-w-0 flex-1 text-xs peer-focus:[&>span]:whitespace-normal">
                  <span title={document.filename} className="block truncate font-medium wrap-anywhere">
                    {document.filename}
                  </span>
                  <span className="text-muted-foreground">{formatFileSize(document.file_size)}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      </div>

      {readyCount > 0 && (
        <p className="border-t pt-3 text-xs text-muted-foreground">
          {selectedIds.length} document{selectedIds.length === 1 ? '' : 's'} included in search
        </p>
      )}
    </div>
  )
}
