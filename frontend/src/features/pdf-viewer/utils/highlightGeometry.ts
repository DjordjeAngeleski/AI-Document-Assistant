import type { PDFPageProxy } from "pdfjs-dist"

type Viewport = ReturnType<PDFPageProxy["getViewport"]>

export interface BoundingBox {
  left: number
  top: number
  right: number
  bottom: number
  coord_origin: "TOPLEFT" | "BOTTOMLEFT"
}

export interface HighlightRectangle {
  left: number
  top: number
  width: number
  height: number
}

export function bboxToHighlight(
  bbox: BoundingBox,
  sourceViewport: Viewport,
  renderViewport: Viewport,
): HighlightRectangle | null {
  const coordinates = [
    bbox.left,
    bbox.top,
    bbox.right,
    bbox.bottom,
  ]

  if (!coordinates.every(Number.isFinite)) {
    return null
  }

  const convertY = (y: number) =>
    bbox.coord_origin === "BOTTOMLEFT"
      ? sourceViewport.height - y
      : y

  const [pdfX1, pdfY1] = sourceViewport.convertToPdfPoint(
    bbox.left,
    convertY(bbox.top),
  )

  const [pdfX2, pdfY2] = sourceViewport.convertToPdfPoint(
    bbox.right,
    convertY(bbox.bottom),
  )

    const [x1, y1] = renderViewport.convertToViewportPoint(
        pdfX1,
        pdfY1,
    )

    const [x2, y2] = renderViewport.convertToViewportPoint(
        pdfX2,
        pdfY2,
    )

  const left = Math.max(0, Math.min(x1, x2))
  const top = Math.max(0, Math.min(y1, y2))

  const right = Math.min(
    renderViewport.width,
    Math.max(x1, x2),
  )

  const bottom = Math.min(
    renderViewport.height,
    Math.max(y1, y2),
  )

  if (right <= left || bottom <= top) {
    return null
  }

  return {
    left: (left / renderViewport.width) * 100,
    top: (top / renderViewport.height) * 100,
    width: ((right - left) / renderViewport.width) * 100,
    height: ((bottom - top) / renderViewport.height) * 100,
  }
}