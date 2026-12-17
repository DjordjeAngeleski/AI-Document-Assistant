import { useEffect, useRef, useState } from 'react'

import {
  ArrowUp,
  Sparkles,
  LoaderCircle,
  CircleAlert,
  Files,
} from 'lucide-react'

import { Button } from '@/components/ui/button'

import { AnswerMessage } from './AnswerMessage'
import { MAX_QUESTION_LENGTH } from '../hooks/useChat'

import type { ChatTurn, CitationTarget } from '../types'
import type { DocumentSelection } from '@/features/documents/hooks/useDocumentSelection'

interface ChatPanelProps {
  turns: ChatTurn[]
  selection: DocumentSelection
  isPending: boolean
  disabledReason: string | null
  onSend: (question: string) => boolean
  onCitationClick: (target: CitationTarget) => void
}

const suggestedQuestions = [
  'What is the maximum reimbursable accommodation cost for domestic business trips?',
  'Who approves purchases above 2500 euros?',
  'What is the maximum hotel reimbursement and how many weeks of parental leave are employees entitled to?',
  'What is the company\'s policy on employee travel to Mars?',
]

export function ChatPanel({
  turns,
  selection,
  isPending,
  disabledReason,
  onSend,
  onCitationClick,
}: ChatPanelProps) {
  const [question, setQuestion] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  const questionLength = Array.from(question.trim()).length
  const isTooLong = questionLength > MAX_QUESTION_LENGTH

  const canSend =
    !disabledReason &&
    !isPending &&
    questionLength > 0 &&
    !isTooLong &&
    selection.selectedIds.length > 0

  useEffect(() => {
    if (turns.length > 0) {
      bottomRef.current?.scrollIntoView({
        block: 'end',
        behavior: 'instant',
      })
    }
  }, [turns])

  function submitQuestion() {
    if (!canSend) return

    if (onSend(question)) {
      setQuestion('')
      inputRef.current?.focus()
    }
  }

  function selectSuggestion(suggestion: string) {
    setQuestion(suggestion)
    inputRef.current?.focus()
  }

  return (
    <div className="flex min-h-full flex-col">
      {turns.length === 0 ? (
        <div className="flex flex-1 items-center justify-center px-6 py-12">
          <section className="w-full max-w-xl space-y-6">
            <div className="space-y-3 text-center">
              <div className="mx-auto flex size-14 items-center justify-center rounded-2xl bg-accent text-primary">
                <Sparkles className="size-7" />
              </div>

              <h1 className="text-3xl font-semibold tracking-tight">
                What would you like to know?
              </h1>

              <p className="text-sm text-muted-foreground">
                Ask a question about your selected documents.
              </p>
            </div>

            <div className="grid gap-2 sm:grid-cols-2">
              {suggestedQuestions.map(suggestion => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => selectSuggestion(suggestion)}
                  className="rounded-xl border bg-background p-4 text-left text-xs leading-relaxed transition-colors hover:border-primary/40 hover:bg-accent/30"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </section>
        </div>
      ) : (
        <div className="mx-auto w-full max-w-3xl flex-1 space-y-8 px-4 py-8 sm:px-8">
          {turns.map(turn => (
            <section
              key={turn.id}
              className="space-y-5"
            >
              <div className="flex justify-end">
                <p className="max-w-[85%] whitespace-pre-wrap wrap-break-word rounded-2xl rounded-br-md bg-accent px-4 py-3 text-sm leading-relaxed">
                  {turn.question}
                </p>
              </div>

              {turn.status === 'pending' && (
                <div
                  role="status"
                  className="flex items-center gap-3 text-sm text-muted-foreground"
                >
                  <LoaderCircle className="size-5 animate-spin text-primary" />
                  Searching documents and generating an answer...
                </div>
              )}

              {turn.status === 'success' && (
                <AnswerMessage
                  answer={turn.answer}
                  documentNames={turn.documentNames}
                  onCitationClick={onCitationClick}
                />
              )}

              {turn.status === 'error' && (
                <div
                  role="alert"
                  className="flex items-start gap-3 rounded-lg border border-destructive/20 bg-destructive/5 p-4"
                >
                  <CircleAlert className="size-5 shrink-0 text-destructive" />

                  <div className="space-y-2">
                    <p className="text-sm font-medium text-destructive">
                      Unable to generate an answer
                    </p>

                    <p className="text-xs text-muted-foreground">
                      {turn.error}
                    </p>

                    <button
                      type="button"
                      disabled={isPending}
                      onClick={() =>
                        selectSuggestion(turn.question)
                      }
                      className="text-xs font-medium text-primary underline"
                    >
                      Edit and resend question
                    </button>
                  </div>
                </div>
              )}
            </section>
          ))}

          <div ref={bottomRef} />
        </div>
      )}

      <div className="sticky bottom-0 bg-workspace px-4 pb-4 pt-3 sm:px-8">
        <div className="mx-auto max-w-3xl space-y-2">
          {disabledReason && (
            <p role="status" className="text-xs text-muted-foreground">
              {disabledReason}
            </p>
          )}

          {selection.selectedIds.length === 0 && (
            <p className="text-xs text-warning">
              Select at least one document to ask a question.
            </p>
          )}

          <form
            onSubmit={event => {
              event.preventDefault()
              submitQuestion()
            }}
            className="space-y-3 rounded-2xl border bg-background p-3 shadow-sm focus-within:border-primary/50"
          >
            <textarea
              ref={inputRef}
              aria-label="Your question"
              aria-invalid={isTooLong}
              value={question}
              rows={2}
              placeholder="Ask anything about your documents..."
              onChange={event => setQuestion(event.target.value)}
              onKeyDown={event => {
                if (
                  event.key === 'Enter' &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault()
                  submitQuestion()
                }
              }}
              className="w-full resize-none bg-transparent px-1 text-sm outline-none placeholder:text-muted-foreground"
            />

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Files className="size-3.5 shrink-0" />

                {selection.mode === 'all'
                  ? `All documents (${selection.readyCount})`
                  : `${selection.selectedIds.length} selected documents`}
              </div>

              <div className="flex items-center gap-3">
                {questionLength > 0 && (
                  <span
                    className={`text-xs tabular-nums ${
                      isTooLong
                        ? 'text-destructive'
                        : 'text-muted-foreground'
                    }`}
                  >
                    {questionLength}/{MAX_QUESTION_LENGTH}
                  </span>
                )}

                <Button
                  type="submit"
                  size="icon"
                  disabled={!canSend}
                  aria-label="Send question"
                  className="rounded-xl"
                >
                  {isPending ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : (
                    <ArrowUp className="size-4" />
                  )}
                </Button>
              </div>
            </div>
          </form>

          <p className="text-center text-[11px] text-muted-foreground">
            Answers are based on your selected documents.
            Verify important information using citations.
          </p>
        </div>
      </div>
    </div>
  )
}