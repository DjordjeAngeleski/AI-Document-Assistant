import { useState } from 'react'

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
      className="p-8 text-center text-sm text-destructive"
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

  const fileUrl = getDocumentFileUrl(
    citation.source.document_id,
  )

  const pageWidth = Math.max(
    1,
    Math.floor((width - PAGE_PADDING) * zoom),
  )

  function changeZoom(delta: number) {
    setZoom(previous =>
      Math.min(
        MAX_ZOOM,
        Math.max(MIN_ZOOM, previous + delta),
      ),
    )
  }

  return (
    <div className="flex h-[70svh] min-h-0 flex-col lg:h-full">
      <header className="flex shrink-0 items-center gap-3 border-b bg-background p-4">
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
          size="icon"
          aria-label="Close PDF viewer"
          onClick={onClose}
        >
          <X className="size-4" />
        </Button>
      </header>

      <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b bg-background px-3 py-2">
        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Previous page"
            disabled={numPages === null || pageNumber <= 1}
            onClick={() => onPageChange(pageNumber - 1)}
          >
            <ChevronLeft className="size-4" />
          </Button>

          <span className="min-w-16 text-center text-xs tabular-nums">
            {pageNumber} / {numPages ?? '—'}
          </span>

          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Next page"
            disabled={
              numPages === null ||
              pageNumber >= numPages
            }
            onClick={() => onPageChange(pageNumber + 1)}
          >
            <ChevronRight className="size-4" />
          </Button>
        </div>

        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Zoom out"
            disabled={zoom <= MIN_ZOOM}
            onClick={() => changeZoom(-ZOOM_STEP)}
          >
            <Minus className="size-4" />
          </Button>

          <button
            type="button"
            title="Reset zoom"
            aria-label="Reset zoom to fit width"
            onClick={() => setZoom(1)}
            className="min-w-12 rounded-md px-2 py-1 text-xs tabular-nums hover:bg-muted"
          >
            {Math.round(zoom * 100)}%
          </button>

          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Zoom in"
            disabled={zoom >= MAX_ZOOM}
            onClick={() => changeZoom(ZOOM_STEP)}
          >
            <Plus className="size-4" />
          </Button>
        </div>
      </div>

      <div
        ref={containerRef}
        className="min-h-0 flex-1 overflow-auto"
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
                    renderTextLayer
                    renderAnnotationLayer={false}
                    loading={<PdfLoading />}
                    error={<PdfError />}
                  >
                      <PdfHighlightLayer spans={citation.source.spans}/>
                  </Page>
                </div>
              )}
          </Document>
        </div>
      </div>
    </div>
  )
}