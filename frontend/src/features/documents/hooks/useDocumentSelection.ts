import { useState } from 'react'
import type { DocumentResponse } from '@/types/api'

export type SelectionMode = 'all' | 'selected'

export function useDocumentSelection(
  documents: DocumentResponse[],
) {
  const [selection, setSelection] =
    useState<string[] | null>(null)

  const readyIds = documents
    .filter(document => document.status === 'ready')
    .map(document => document.document_id)

  const mode: SelectionMode =
    selection === null ? 'all' : 'selected'

  const selectedIds = selection === null
    ? readyIds
    : readyIds.filter(id => selection.includes(id))

  function setMode(nextMode: SelectionMode) {
    setSelection(previous =>
      nextMode === 'all'
        ? null
        : previous ?? readyIds,
    )
  }

  function toggleDocument(documentId: string) {
    if (!readyIds.includes(documentId)) return

    setSelection(previous => {
      const current = previous ?? readyIds

      return current.includes(documentId)
        ? current.filter(id => id !== documentId)
        : [...current, documentId]
    })
  }

  return {
    mode,
    readyCount: readyIds.length,
    selectedIds,
    documentIds: mode === 'all' ? null : selectedIds,
    setMode,
    toggleDocument,
  }
}

export type DocumentSelection = ReturnType<
  typeof useDocumentSelection
>