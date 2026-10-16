import { useState, useRef, useEffect, type DragEvent, type ChangeEvent } from 'react'
import { UploadCloud, Film, X, AlertCircle } from 'lucide-react'
import { Button } from '../ui/Button'
import { formatBytes } from '../../lib/formatters'

const ALLOWED_EXTENSIONS = ['.mp4', '.avi', '.mov', '.mkv', '.webm']
const MAX_UPLOAD_BYTES = 500 * 1024 * 1024 // 500 MB

interface VideoDropzoneProps {
  selectedFile: File | null
  onFileSelect: (file: File | null) => void
  disabled?: boolean
}

export function VideoDropzone({
  selectedFile,
  onFileSelect,
  disabled = false,
}: VideoDropzoneProps) {
  const [isDragging, setIsDragging] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl)
    }
  }, [previewUrl])

  const validateFile = (file: File): boolean => {
    setErrorMessage(null)
    const ext = '.' + file.name.split('.').pop()?.toLowerCase()
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      setErrorMessage(
        `Unsupported file type "${ext}". Allowed formats: ${ALLOWED_EXTENSIONS.join(', ')}`
      )
      return false
    }

    if (file.size > MAX_UPLOAD_BYTES) {
      setErrorMessage(
        `File size (${formatBytes(file.size)}) exceeds maximum limit of 500 MB.`
      )
      return false
    }

    if (file.size === 0) {
      setErrorMessage('The selected file is empty (0 bytes).')
      return false
    }

    return true
  }

  const handleDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    if (!disabled) setIsDragging(true)
  }

  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
  }

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    if (disabled) return

    const files = e.dataTransfer.files
    if (files && files.length > 0) {
      const file = files[0]
      if (validateFile(file)) {
        if (previewUrl) URL.revokeObjectURL(previewUrl)
        setPreviewUrl(URL.createObjectURL(file))
        onFileSelect(file)
      }
    }
  }

  const handleFileInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files
    if (files && files.length > 0) {
      const file = files[0]
      if (validateFile(file)) {
        if (previewUrl) URL.revokeObjectURL(previewUrl)
        setPreviewUrl(URL.createObjectURL(file))
        onFileSelect(file)
      }
    }
  }

  const handleRemove = () => {
    setErrorMessage(null)
    setPreviewUrl(null)
    onFileSelect(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  return (
    <div className="w-full space-y-3">
      <input
        ref={fileInputRef}
        type="file"
        accept={ALLOWED_EXTENSIONS.join(',')}
        className="hidden"
        onChange={handleFileInputChange}
        disabled={disabled}
      />

      {!selectedFile ? (
        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => !disabled && fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-[var(--mp-radius-card)] p-8 text-center cursor-pointer transition-colors ${
            isDragging
              ? 'border-[var(--mp-color-brand-primary)] bg-[var(--mp-color-brand-primarySubtle)]'
              : 'border-[var(--mp-border-color-strong)] bg-white hover:bg-[var(--mp-color-neutral-gray50)]'
          } ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          <div className="w-12 h-12 mx-auto mb-3 rounded-full bg-[var(--mp-color-neutral-gray100)] flex items-center justify-center text-[var(--mp-color-neutral-gray600)]">
            <UploadCloud className="w-6 h-6" />
          </div>
          <h4 className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)] mb-1">
            Drag and drop match footage here, or browse
          </h4>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mb-3">
            Supports MP4, AVI, MOV, MKV, WebM up to 500 MB
          </p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={disabled}
            onClick={(e) => {
              e.stopPropagation()
              fileInputRef.current?.click()
            }}
          >
            Select Video File
          </Button>
        </div>
      ) : (
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-4 overflow-hidden">
          <div className="flex items-start justify-between gap-3 mb-3">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-10 h-10 rounded-lg bg-[var(--mp-color-brand-primarySubtle)] text-[var(--mp-color-brand-primary)] flex items-center justify-center shrink-0">
                <Film className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-medium text-[var(--mp-color-neutral-gray900)] truncate">
                  {selectedFile.name}
                </p>
                <p className="text-xs text-[var(--mp-color-neutral-gray500)]">
                  {formatBytes(selectedFile.size)} • {selectedFile.type || 'video'}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={handleRemove}
              disabled={disabled}
              className="text-[var(--mp-color-neutral-gray400)] hover:text-[var(--mp-color-neutral-gray700)] p-1 rounded transition-colors disabled:opacity-50"
              aria-label="Remove selected file"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {previewUrl && (
            <div className="mt-2 rounded-lg overflow-hidden bg-black aspect-video max-h-64 flex items-center justify-center">
              <video
                src={previewUrl}
                controls
                playsInline
                className="w-full h-full object-contain"
              />
            </div>
          )}
        </div>
      )}

      {errorMessage && (
        <div className="flex items-center gap-2 p-3 text-xs bg-red-50 border border-red-200 text-[var(--mp-color-semantic-error)] rounded-[var(--mp-radius-control)]">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
    </div>
  )
}
