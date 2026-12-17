import { useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { Upload, LoaderCircle } from 'lucide-react'

import { Button } from '@/components/ui/button'

const MAX_PDF_SIZE = 50 * 1024 * 1024

interface PdfUploadZoneProps {
  onFiles: (files: File[]) => void
  isUploading: boolean
  compact?: boolean
}

export function PdfUploadZone({
  onFiles,
  isUploading,
  compact = false,
}: PdfUploadZoneProps) {
  const [errors, setErrors] = useState<string[]>([])

  const {
    getRootProps,
    getInputProps,
    isDragActive,
    open,
  } = useDropzone({
    accept: {
      'application/pdf': ['.pdf'],
    },
    maxSize: MAX_PDF_SIZE,
    minSize: 1,
    multiple: true,
    disabled: isUploading,
    noClick: true,
    noKeyboard: true,

    onDrop: (acceptedFiles, rejectedFiles) => {
      setErrors(
        rejectedFiles.flatMap(({ file, errors }) =>
          errors.map(
            (error) => `${file.name}: ${error.message}`,
          ),
        ),
      )

      if (acceptedFiles.length > 0) {
        onFiles(acceptedFiles)
      }
    },
  })

  return (
    <div className="space-y-2">
      <div
        {...getRootProps()}
        className={`
          flex flex-col items-center justify-center
          gap-3 rounded-xl border border-dashed
          text-center transition-colors
          ${compact ? 'p-4' : 'min-h-48 p-6'}
          ${
            isDragActive
              ? 'border-primary bg-accent'
              : 'border-primary/40 bg-background'
          }
        `}
      >
        <input {...getInputProps()} />

        <div className="flex size-10 items-center justify-center rounded-lg bg-accent text-primary">
          {isUploading ? (
            <LoaderCircle className="size-5 animate-spin" />
          ) : (
            <Upload className="size-5" />
          )}
        </div>

        <p className="text-sm font-medium">
          {isUploading
            ? 'Uploading PDFs...'
            : isDragActive
              ? 'Drop PDFs here'
              : 'Drag and drop PDF files here'}
        </p>

        <Button
          type="button"
          size={compact ? 'sm' : 'default'}
          disabled={isUploading}
          onClick={open}
        >
          <Upload className="size-4" />
          Choose PDF files
        </Button>

        <p className="text-xs text-muted-foreground">
          PDF files up to 50 MiB
        </p>
      </div>

      {errors.length > 0 && (
        <div role="alert" className="space-y-1 text-xs text-destructive">
          {errors.map((error, index) => (
            <p key={`${error}-${index}`}>{error}</p>
          ))}
        </div>
      )}
    </div>
  )
}