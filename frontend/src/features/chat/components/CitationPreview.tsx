import { FileText, X } from 'lucide-react'
import { Button } from '@/components/ui/button'

import type { CitationTarget } from '../types'

interface CitationPreviewProps {
  citation: CitationTarget
  onClose: () => void
}

export function CitationPreview({
  citation,
  onClose,
}: CitationPreviewProps) {
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b bg-background p-4">
        <FileText className="size-5 shrink-0 text-primary" />

        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">
            {citation.filename}
          </p>

          <p className="text-xs text-muted-foreground">
            Page {citation.pageNumber}
          </p>
        </div>

        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label="Close citation preview"
          onClick={onClose}
        >
          <X className="size-4" />
        </Button>
      </header>

      <div className="space-y-3 p-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Retrieved source passage
        </p>

        <div className="rounded-lg border bg-background p-5">
          <p className="whitespace-pre-wrap wrap-break-word text-sm leading-relaxed">
            {citation.source.text}
          </p>
        </div>

        <p className="text-xs text-muted-foreground">
          This passage may span multiple pages.
          Original PDF rendering will be available in the PDF viewer.
        </p>
      </div>
    </div>
  )
}