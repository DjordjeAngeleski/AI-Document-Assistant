import { apiRequest, getApiUrl } from '@/api/client'
import type { DocumentResponse } from '@/types/api'


export async function getDocuments(
  signal?: AbortSignal,
): Promise<DocumentResponse[]> {
  const response = await apiRequest('/documents', { signal })

  return response.json()
}

export async function uploadDocument(
  file: File,
): Promise<DocumentResponse> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await apiRequest('/documents', {
    method: 'POST',
    body: formData,
  })

  return response.json()
}

export async function deleteDocument(
  documentId: string,
): Promise<void> {
  await apiRequest(
    `/documents/${encodeURIComponent(documentId)}`,
    { method: 'DELETE' },
  )
}

export function getDocumentFileUrl(
  documentId: string,
): string {
  return getApiUrl(
    `/documents/${encodeURIComponent(documentId)}/file`,
  )
}