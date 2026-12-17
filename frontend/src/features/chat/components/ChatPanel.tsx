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
  activeCitation: CitationTarget | null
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
  activeCitation,
  turns,
  selection,
  isPending,
  disabledReason,
  onSend,
  onCitationClick,
}: ChatPanelProps) {
  const [question, setQuestion] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const messagesRef = useRef<HTMLDivElement>(null)

  const questionLength = Array.from(question.trim()).length
  const isTooLong = questionLength > MAX_QUESTION_LENGTH

  const canSend =
    !disabledReason &&
    !isPending &&
    questionLength > 0 &&
    !isTooLong &&
    selection.selectedIds.length > 0

  useEffect(() => {
    const messages = messagesRef.current
    if (messages) messages.scrollTop = messages.scrollHeight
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
    <div className="flex min-h-0 flex-1 flex-col">
      {turns.length === 0 ? (
        <div className="flex min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-6 sm:py-10">
          <section className="m-auto w-full max-w-xl space-y-5">
            <div className="space-y-3 text-center">
              <div className="mx-auto flex size-14 items-center justify-center rounded-2xl bg-accent text-primary">
                <Sparkles className="size-7" />
              </div>

              <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
                What would you like to know?
              </h1>

              <p className="text-sm text-muted-foreground">
                Ask a question about your selected documents.
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {suggestedQuestions.map(suggestion => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => selectSuggestion(suggestion)}
                  className="rounded-xl border bg-background p-3 text-left text-sm leading-relaxed transition-colors hover:border-primary/50 hover:bg-accent/40 focus-visible:border-primary focus-visible:bg-accent/50 sm:p-4"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </section>
        </div>
      ) : (
        <div ref={messagesRef} role="log" aria-label="Conversation" className="min-h-0 flex-1 space-y-9 overflow-y-auto overscroll-contain px-4 py-6 sm:px-6 sm:py-8">
          {turns.map(turn => (
            <section
              key={turn.id}
              className="mx-auto max-w-3xl space-y-5"
            >
              <div className="flex justify-end">
                <p className="max-w-[85%] whitespace-pre-wrap wrap-anywhere rounded-2xl rounded-br-md bg-accent px-4 py-3 text-sm leading-relaxed">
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
                  turnId={turn.id}
                  activeCitation={activeCitation}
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

        </div>
      )}

      <div className="max-h-full shrink-0 overflow-y-auto bg-workspace px-3 pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:px-6 sm:pt-3">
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
            className="space-y-2 rounded-2xl border bg-background p-3 shadow-sm focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/15"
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
              className="block w-full resize-none bg-transparent px-1 text-base outline-none placeholder:text-muted-foreground sm:text-sm"
            />

            <div className="flex items-center justify-between gap-2">
              <div className="flex min-w-0 items-center gap-1.5 text-xs text-muted-foreground">
                <Files className="size-3.5 shrink-0" />

                {selection.mode === 'all'
                  ? `All documents (${selection.readyCount})`
                  : `${selection.selectedIds.length} selected document${selection.selectedIds.length === 1 ? '' : 's'}`}
              </div>

              <div className="flex shrink-0 items-center gap-2">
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
                  className="size-9 rounded-xl"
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

          {isTooLong && (
            <p role="alert" className="text-xs text-destructive">
              Shorten your question to {MAX_QUESTION_LENGTH} characters or fewer.
            </p>
          )}
          <p className="text-center text-xs text-muted-foreground [@media(max-height:32rem)]:hidden">
            Answers are based on your selected documents.
            Verify important information using citations.
          </p>
        </div>
      </div>
    </div>
  )
}