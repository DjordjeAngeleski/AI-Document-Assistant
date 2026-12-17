import type { ReactNode } from 'react'
import { FileText, Trash2 } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { formatFileSize } from '@/lib/format'
import type { DocumentResponse } from '@/types/api'

import { DocumentScopeControls } from './DocumentScopeControls'
import type { DocumentSelection } from '../hooks/useDocumentSelection'

interface KnowledgeBasePageProps {
  documents: DocumentResponse[]
  selection: DocumentSelection
  uploadZone: ReactNode
  onDelete: (document: DocumentResponse) => void
  isRemoving: boolean
}

export function KnowledgeBasePage({
  documents,
  selection,
  uploadZone,
  onDelete,
  isRemoving,
}: KnowledgeBasePageProps) {
  const readyDocuments = documents.filter(
    document => document.status === 'ready',
  )

  return (
    <div className="mx-auto w-full max-w-4xl space-y-6 p-6 lg:p-10">
      <div className="space-y-2">
        <p className="text-xs font-semibold uppercase tracking-widest text-primary">
          Workspace / Knowledge base
        </p>

        <h1 className="text-3xl font-semibold tracking-tight">
          Manage your sources
        </h1>

        <p className="text-sm text-muted-foreground">
          {readyDocuments.length} searchable documents
        </p>
      </div>

      {uploadZone}

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">
            Your documents
          </h2>

          <DocumentScopeControls selection={selection} />
        </div>

        {readyDocuments.length === 0 ? (
          <div className="rounded-xl border bg-background p-8 text-center">
            <FileText className="mx-auto mb-3 size-8 text-muted-foreground" />

            <p className="text-sm font-medium">
              No searchable documents yet
            </p>

            <p className="mt-1 text-xs text-muted-foreground">
              Uploaded PDFs will appear here after indexing.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto rounded-xl border bg-background">
            <table className="w-full text-left text-sm">
              <thead className="border-b bg-muted/50 text-xs text-muted-foreground">
                <tr>
                  <th scope="col" className="w-12 p-3">Use</th>
                  <th scope="col" className="p-3">Document</th>
                  <th scope="col" className="p-3">Size</th>
                  <th scope="col" className="p-3 text-right">
                    Actions
                  </th>
                </tr>
              </thead>

              <tbody className="divide-y">
                {readyDocuments.map(document => (
                  <tr
                    key={document.document_id}
                    className="transition-colors hover:bg-muted/30"
                  >
                    <td className="p-3">
                      <input
                        type="checkbox"
                        aria-label={`Select ${document.filename}`}
                        checked={selection.selectedIds.includes(
                          document.document_id,
                        )}
                        onChange={() =>
                          selection.toggleDocument(
                            document.document_id,
                          )
                        }
                        className="size-4 cursor-pointer accent-primary"
                      />
                    </td>

                    <td className="p-3">
                      <div className="flex items-center gap-2">
                        <FileText className="size-4 shrink-0 text-primary" />
                        <span className="break-all font-medium">
                          {document.filename}
                        </span>
                      </div>
                    </td>

                    <td className="whitespace-nowrap p-3 text-xs text-muted-foreground">
                      {formatFileSize(document.file_size)}
                    </td>

                    <td className="p-3 text-right">
                      <Button
                        variant="ghost"
                        size="icon"
                        disabled={isRemoving}
                        aria-label={`Delete ${document.filename}`}
                        onClick={() => onDelete(document)}
                        className="text-muted-foreground hover:text-destructive"
                      >
                        <Trash2 className="size-4" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}