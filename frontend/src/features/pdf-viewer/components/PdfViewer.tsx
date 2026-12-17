import { useLayoutEffect, useRef, useState } from 'react'

import { Document, Page, pdfjs } from 'react-pdf'

import {
  ChevronLeft,
  ChevronRight,
  FileText,
  LoaderCircle,
  Minus,
  Plus,
  X,
} from 'lucide-react'

import { Button } from '@/components/ui/button'
import { getDocumentFileUrl } from '@/api/documents'

import { useContainerWidth } from '../hooks/useContainerWidth'
import type { CitationTarget } from '@/features/chat/types'

import 'react-pdf/dist/Page/TextLayer.css'

import { PdfHighlightLayer } from './PdfHighlightLayer'


pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString()

const MIN_ZOOM = 0.5
const MAX_ZOOM = 3
const ZOOM_STEP = 0.25
const PAGE_PADDING = 32

interface PdfViewerProps {
  citation: CitationTarget
  pageNumber: number
  onPageChange: (pageNumber: number) => void
  onClose: () => void
}

function PdfLoading() {
  return (
    <div
      role="status"
      className="flex items-center justify-center gap-2 p-8 text-sm text-muted-foreground"
    >
      <LoaderCircle className="size-5 animate-spin text-primary" />
      Loading PDF...
    </div>
  )
}

function PdfError() {
  return (
    <div
      role="alert"
      className="max-w-72 p-6 text-center text-sm text-destructive"
    >
      Unable to display this PDF.
      The document may be unavailable or unsupported.
    </div>
  )
}

export function PdfViewer({
  citation,
  pageNumber,
  onPageChange,
  onClose,
}: PdfViewerProps) {
  const [numPages, setNumPages] = useState<number | null>(null)
  const [zoom, setZoom] = useState(1)

  const { containerRef, width } = useContainerWidth()

  // A new click creates a fresh target, even for the same page and source.
  // Keep the guard above Page so zoom and page remounts cannot re-center it.
  const scrolledTarget = useRef<CitationTarget | null>(null)
  const firstHighlightRef = useRef<HTMLDivElement>(null)
  const [renderedPage, setRenderedPage] = useState<number | null>(null)

  useLayoutEffect(() => {
    const pane = containerRef.current
    const highlight = firstHighlightRef.current
    if (
      !pane || !highlight ||
      renderedPage !== pageNumber || pageNumber !== citation.pageNumber ||
      scrolledTarget.current === citation
    ) return

    const box = highlight.getBoundingClientRect()
    const bounds = pane.getBoundingClientRect()
    scrolledTarget.current = citation
    pane.scrollTo({
      top: pane.scrollTop + box.top - bounds.top -
        Math.max(16, (pane.clientHeight - box.height) / 2),
      left: pane.scrollLeft + box.left - bounds.left -
        Math.max(16, (pane.clientWidth - box.width) / 2),
    })
  }, [citation, containerRef, pageNumber, renderedPage])

  const fileUrl = getDocumentFileUrl(
    citation.source.document_id,
  )

  const pageWidth = Math.max(
    1,
    Math.floor((width - PAGE_PADDING) * zoom),
  )

  function navigate(page: number) {
    // A manual page turn cancels a pending jump, even if rendering is slow.
    scrolledTarget.current = citation
    setRenderedPage(null)
    onPageChange(page)
  }

  function changeZoom(delta: number) {
    setZoom(previous =>
      Math.min(
        MAX_ZOOM,
        Math.max(MIN_ZOOM, previous + delta),
      ),
    )
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <header className="flex shrink-0 items-center gap-3 border-b bg-background p-3 lg:p-4">
        <FileText className="size-5 shrink-0 text-primary" />

        <div className="min-w-0 flex-1">
          <p
            title={citation.filename}
            className="truncate text-sm font-semibold"
          >
            {citation.filename}
          </p>

          <p className="text-xs text-muted-foreground">
            Original document
          </p>
        </div>

        <Button
          type="button"
          variant="ghost"
          size="icon-lg"
          aria-label="Close PDF viewer"
          onClick={onClose}
        >
          <X className="size-4" />
        </Button>
      </header>

      <div role="group" aria-label="PDF controls" className="flex shrink-0 flex-wrap items-center justify-between gap-1 border-b bg-background px-2 py-2 lg:px-3">
        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-lg"
            aria-label="Previous page"
            disabled={numPages === null || pageNumber <= 1}
            onClick={() => navigate(pageNumber - 1)}
          >
            <ChevronLeft className="size-4" />
          </Button>

          <span aria-live="polite" className="min-w-14 text-center text-xs tabular-nums">
            {pageNumber} / {numPages ?? '—'}
          </span>

          <Button
            type="button"
            variant="ghost"
            size="icon-lg"
            aria-label="Next page"
            disabled={
              numPages === null ||
              pageNumber >= numPages
            }
            onClick={() => navigate(pageNumber + 1)}
          >
            <ChevronRight className="size-4" />
          </Button>
        </div>

        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-lg"
            aria-label="Zoom out"
            disabled={numPages === null || zoom <= MIN_ZOOM}
            onClick={() => changeZoom(-ZOOM_STEP)}
          >
            <Minus className="size-4" />
          </Button>

          <button
            type="button"
            title="Reset zoom"
            aria-label={`Zoom ${Math.round(zoom * 100)}%. Reset zoom to fit width`}
            disabled={numPages === null}
            onClick={() => setZoom(1)}
            className="min-w-12 rounded-md px-1 py-2 text-xs tabular-nums hover:bg-muted"
          >
            {Math.round(zoom * 100)}%
          </button>

          <Button
            type="button"
            variant="ghost"
            size="icon-lg"
            aria-label="Zoom in"
            disabled={numPages === null || zoom >= MAX_ZOOM}
            onClick={() => changeZoom(ZOOM_STEP)}
          >
            <Plus className="size-4" />
          </Button>
        </div>
      </div>

      <div
        ref={containerRef}
        role="region"
        aria-label="PDF page"
        tabIndex={0}
        className="min-h-0 flex-1 overflow-auto overscroll-contain [scrollbar-gutter:stable] focus-visible:-outline-offset-2"
      >
        <div className="mx-auto w-max min-w-full p-4">
          <Document
            file={fileUrl}
            suspense={false}
            loading={<PdfLoading />}
            error={<PdfError />}
            onLoadSuccess={({ numPages: total }) => {
              setNumPages(total)
            }}
          >
            {numPages !== null &&
              (
                pageNumber < 1 ||
                pageNumber > numPages
              ) && (
                <p
                  role="alert"
                  className="p-4 text-sm text-destructive"
                >
                  The requested page does not exist.
                </p>
              )}

            {numPages !== null &&
              pageNumber >= 1 &&
              pageNumber <= numPages &&
              width > 0 && (
                <div className="mx-auto w-max shadow-md">
                  <Page
                    pageNumber={pageNumber}
                    width={pageWidth}
                    onRenderSuccess={page => setRenderedPage(page.pageNumber)}
                    renderTextLayer
                    renderAnnotationLayer={false}
                    loading={<PdfLoading />}
                    error={<PdfError />}
                  >
                    <PdfHighlightLayer
                      spans={citation.source.spans}
                      firstHighlightRef={firstHighlightRef}
                    />
                  </Page>
                </div>
              )}
          </Document>
        </div>
      </div>
    </div>
  )
}