import { useRef } from 'react'
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  getDocuments,
  uploadDocument,
} from '@/api/documents'

import type { DocumentResponse } from '@/types/api'
import { deleteDocument } from '@/api/documents'


const DOCUMENTS_QUERY_KEY = ['documents'] as const
const POLLING_INTERVAL = 2_000

export function useDocuments() {
  const queryClient = useQueryClient()
  const uploadLock = useRef(false)

  const documents = useQuery({
    queryKey: DOCUMENTS_QUERY_KEY,
    queryFn: ({ signal }) => getDocuments(signal),

    refetchInterval: (query) => {
      const hasProcessingDocuments =
        query.state.data?.some(
          (document) => document.status === 'processing',
        )

      return hasProcessingDocuments
        ? POLLING_INTERVAL
        : false
    },
  })

  const upload = useMutation({
    mutationFn: async (files: File[]) => {
      const errors: string[] = []

      for (const file of files) {
        let document: DocumentResponse

        try {
          document = await uploadDocument(file)
        } catch (error) {
          const message =
            error instanceof Error
              ? error.message
              : 'Unable to upload document'

          errors.push(`${file.name}: ${message}`)
          continue
        }

        await queryClient.cancelQueries({
          queryKey: DOCUMENTS_QUERY_KEY,
        })

        queryClient.setQueryData<DocumentResponse[]>(
          DOCUMENTS_QUERY_KEY,
          (previous = []) => [
            document,
            ...previous.filter(
              (item) =>
                item.document_id !== document.document_id,
            ),
          ],
        )
      }

      return errors
    },

    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: DOCUMENTS_QUERY_KEY,
      }),
  })

  function uploadFiles(files: File[]) {
    if (files.length === 0 || uploadLock.current) {
      return
    }

    uploadLock.current = true

    upload.mutate(files, {
      onSettled: () => {
        uploadLock.current = false
      },
    })
  }
  
  const remove = useMutation({
    mutationFn: (document: DocumentResponse) =>
      deleteDocument(document.document_id),

    onSuccess: async (_, document) => {
      await queryClient.cancelQueries({
        queryKey: DOCUMENTS_QUERY_KEY,
      })

      queryClient.setQueryData<DocumentResponse[]>(
        DOCUMENTS_QUERY_KEY,
        previous => previous?.filter(
          item => item.document_id !== document.document_id,
        ),
      )
    },

    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: DOCUMENTS_QUERY_KEY,
      }),
  })
    return {
    documents,
    upload,
    uploadFiles,
    remove,
  }
}