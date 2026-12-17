import { useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'

import { askQuestion } from '@/api/query'

import type { DocumentResponse } from '@/types/api'
import type { ChatTurn } from '../types'

export const MAX_QUESTION_LENGTH = 1_000

export function useChat() {
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const requestLock = useRef(false)

  const query = useMutation({
    mutationFn: askQuestion,
    retry: false,
    networkMode: 'always',
  })

  function sendQuestion(
    question: string,
    documentIds: string[] | null,
    documents: DocumentResponse[],
  ): boolean {
    const normalizedQuestion = question.trim()

    if (
      requestLock.current ||
      !normalizedQuestion ||
      Array.from(normalizedQuestion).length > MAX_QUESTION_LENGTH ||
      documentIds?.length === 0 ||
      !documents.some(document =>
        document.status === 'ready' &&
        (
          documentIds === null ||
          documentIds.includes(document.document_id)
        ),
      )
    ) {
      return false
    }

    requestLock.current = true

    const turn: ChatTurn = {
      id: crypto.randomUUID(),
      question: normalizedQuestion,
      documentIds: documentIds === null
        ? null
        : [...documentIds],
      documentNames: Object.fromEntries(
        documents.map(document => [
          document.document_id,
          document.filename,
        ]),
      ),
      status: 'pending',
    }

    setTurns(previous => [...previous, turn])

    async function generateAnswer() {
      try {
        const answer = await query.mutateAsync({
          question: turn.question,
          document_ids: turn.documentIds,
        })

        setTurns(previous =>
          previous.map(item =>
            item.id === turn.id
              ? {
                  ...turn,
                  status: 'success',
                  answer,
                }
              : item,
          ),
        )
      } catch (error) {
        const message = error instanceof Error
          ? error.message
          : 'Unable to generate an answer.'

        setTurns(previous =>
          previous.map(item =>
            item.id === turn.id
              ? {
                  ...turn,
                  status: 'error',
                  error: message,
                }
              : item,
          ),
        )
      } finally {
        requestLock.current = false
      }
    }

    void generateAnswer()

    return true
  }

  return {
    turns,
    isPending: query.isPending,
    sendQuestion,
  }
}