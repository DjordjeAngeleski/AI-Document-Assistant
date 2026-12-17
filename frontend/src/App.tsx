import { useQuery } from '@tanstack/react-query'

import { getHealth } from '@/api/health'

import { WorkspaceLayout } from '@/components/layout/WorkspaceLayout'
import { KnowledgeBaseSidebar } from '@/features/documents/components/KnowledgeBaseSidebar'

import { FirstUseScreen } from '@/features/chat/components/FirstUseScreen'

import { useDocuments } from '@/features/documents/hooks/useDocuments'
import { DocumentFeedback } from '@/features/documents/components/DocumentFeedback'
import { PdfUploadZone } from '@/features/documents/components/PdfUploadZone'

import { LoaderCircle } from 'lucide-react'

import { useState } from 'react'
import { ApiError } from '@/api/client'

import { useDocumentSelection } from '@/features/documents/hooks/useDocumentSelection'
import { KnowledgeBasePage } from '@/features/documents/components/KnowledgeBasePage'

import type { WorkspaceView } from '@/components/layout/AppHeader'
import type { DocumentResponse } from '@/types/api'

import { useChat } from '@/features/chat/hooks/useChat'
import { ChatPanel } from '@/features/chat/components/ChatPanel'
import { PdfViewer } from './features/pdf-viewer/components/PdfViewer'

import type { CitationTarget } from '@/features/chat/types'



function App() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => getHealth(signal),
    refetchInterval: 15_000,
  })
  const {
    documents,
    upload,
    uploadFiles,
    remove,
  } = useDocuments()

  const records = documents.data ?? []
  const selection = useDocumentSelection(records)

  function requestDelete(document: DocumentResponse) {
    if (remove.isPending) return

    const confirmed = window.confirm(
      `Delete "${document.filename}" from your knowledge base?`,
    )

    if (confirmed) {
      remove.mutate(document)
    }
  }
  const readyDocuments = records.filter(
    (document) => document.status === 'ready',
  )

  const hasProcessingDocuments = records.some(
    (document) => document.status === 'processing',
  )

  const hasDocuments =
    readyDocuments.length > 0 || hasProcessingDocuments

  const [activeView, setActiveView] =
    useState<WorkspaceView>('ask')

  const chat = useChat()

  const [activeCitation, setActiveCitation] =
    useState<CitationTarget | null>(null)

  const [viewerPage, setViewerPage] = useState(1)

  function openCitation(target: CitationTarget) {
    setActiveCitation(target)
    setViewerPage(target.pageNumber)
  }
    
  const chatDisabledReason =
  health.isPending
    ? 'Connecting to server...'
    : health.isError
      ? 'Server is currently unavailable.'
      : documents.isError
        ? 'Unable to verify the available documents.'
        : null

  const feedback = (
    <DocumentFeedback
      documents={records}
      uploadErrors={upload.data ?? []}
      isRemoving={remove.isPending}
      onDismissFailure={document => remove.mutate(document)}
    />
  )

  function closeViewer() {
    setActiveCitation(null)
  }

  return (
    <WorkspaceLayout
      onCloseViewer={closeViewer}
      showSidebarTrigger={hasDocuments}
      feedback={activeView === 'ask' ? feedback : null}
      viewer={
        activeView === 'ask' && readyDocuments.length > 0 && activeCitation ? (
          <PdfViewer
            key={activeCitation.source.document_id}
            citation={activeCitation}
            pageNumber={viewerPage}
            onPageChange={setViewerPage}
            onClose={closeViewer}
          />
        ) : undefined
      }
      activeView={activeView}
      onViewChange={setActiveView}
      sidebar={
        activeView === 'ask' ? (
        <KnowledgeBaseSidebar
          documents={records}
          feedback={feedback}
          uploadZone={
            hasDocuments ? (
              <PdfUploadZone
                compact
                onFiles={uploadFiles}
                isUploading={upload.isPending}
              />
            ) : undefined
          }
          selection={selection}
        />
        ) : null
      }
    >
      {remove.isError && (
        <div
          role="alert"
          className="m-4 space-y-2 rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive"
        >
          <p className="font-medium">
            Unable to remove {remove.variables?.filename}
          </p>

          <p>{remove.error.message}</p>

          <div className="flex gap-3">
            {!(remove.error instanceof ApiError &&
              remove.error.status === 404) && (
              <button
                type="button"
                className="font-medium underline"
                onClick={() => {
                  if (remove.variables) {
                    remove.mutate(remove.variables)
                  }
                }}
              >
                Try again
              </button>
            )}

            <button
              type="button"
              className="font-medium underline"
              onClick={() => remove.reset()}
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
      {documents.isError && (
        <div role="alert" className="m-4 rounded-lg border p-4 text-sm text-destructive">
          Unable to refresh your knowledge base.

          <button
            type="button"
            className="ml-2 font-medium underline"
            onClick={() => void documents.refetch()}
          >
            Try again
          </button>
        </div>
      )}

      {documents.isPending ? (
        <div role="status" className="flex flex-1 items-center justify-center gap-2 text-sm text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" />
          Loading knowledge base...
        </div>
      ) : documents.isError && !documents.data ? (
        <div className="p-6 text-sm text-muted-foreground">
          Your documents could not be loaded.
        </div>
        ) : activeView === 'knowledge-base' ? (
        <KnowledgeBasePage
          feedback={feedback}
          documents={records}
          selection={selection}
          isRemoving={remove.isPending}
          onDelete={requestDelete}
          uploadZone={
            <PdfUploadZone
              onFiles={uploadFiles}
              isUploading={upload.isPending}
            />
          }
        />
      ) : readyDocuments.length > 0 ? (
          <ChatPanel
            activeCitation={activeCitation}
            turns={chat.turns}
            selection={selection}
            isPending={chat.isPending}
            disabledReason={chatDisabledReason}
            onSend={question =>
              chat.sendQuestion(
                question,
                selection.documentIds,
                records,
              )
            }
            onCitationClick={openCitation}
          />
      ) : hasProcessingDocuments ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center">
          <LoaderCircle className="size-8 animate-spin text-primary" />

          <h1 className="text-xl font-semibold">
            Preparing your knowledge base
          </h1>

          <p className="text-sm text-muted-foreground">
            Your documents will be searchable after indexing.
          </p>
        </div>
      ) : (
        <FirstUseScreen
          uploadZone={
            <PdfUploadZone
              onFiles={uploadFiles}
              isUploading={upload.isPending}
            />
          }
        />
      )}
    </WorkspaceLayout>
  )
}
export default App