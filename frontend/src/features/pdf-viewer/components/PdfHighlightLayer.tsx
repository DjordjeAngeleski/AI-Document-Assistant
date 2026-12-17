import type { Ref } from "react"
import { usePageContext } from "react-pdf"

import {
  bboxToHighlight,
  type BoundingBox,
  type HighlightRectangle,
} from "@/features/pdf-viewer/utils/highlightGeometry"

interface PdfHighlightLayerProps {
  firstHighlightRef?: Ref<HTMLDivElement>
  spans: readonly {
    page_number: number
    bbox: BoundingBox
  }[]
}

export function PdfHighlightLayer({
  spans,
  firstHighlightRef,
}: PdfHighlightLayerProps) {
  const context = usePageContext()

  if (!context?.page) {
    return null
  }

  const { page, pageNumber, scale, rotate } = context

  const sourceViewport = page.getViewport({
    scale: 1,
    rotation: page.rotate,
  })

  const renderViewport = page.getViewport({
    scale,
    rotation: rotate,
  })

  const highlights = new Map<string, HighlightRectangle>()

  for (const span of spans) {
    if (span.page_number !== pageNumber) {
      continue
    }

    const rectangle = bboxToHighlight(
      span.bbox,
      sourceViewport,
      renderViewport,
    )

    if (!rectangle) {
      continue
    }

    const key = JSON.stringify(rectangle)
    highlights.set(key, rectangle)
  }

  if (highlights.size === 0) {
    return null
  }

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 z-10 overflow-hidden"
    >
      {Array.from(highlights.entries()).map(
        ([key, rectangle], index) => (
          <div
            key={key}
            ref={index === 0 ? firstHighlightRef : undefined}
            className="absolute rounded-sm border border-amber-500/50 bg-yellow-400/30"
            style={{
              left: `${rectangle.left}%`,
              top: `${rectangle.top}%`,
              width: `${rectangle.width}%`,
              height: `${rectangle.height}%`,
            }}
          />
        ),
      )}
    </div>
  )
}