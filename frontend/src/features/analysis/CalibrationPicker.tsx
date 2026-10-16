import { useState, useRef, type ChangeEvent } from 'react'
import { FileJson, X, AlertCircle, CheckCircle2 } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { formatBytes } from '../../lib/formatters'

interface CalibrationPickerProps {
  selectedFile: File | null
  onFileSelect: (file: File | null) => void
  disabled?: boolean
}

export function CalibrationPicker({
  selectedFile,
  onFileSelect,
  disabled = false,
}: CalibrationPickerProps) {
  const [error, setError] = useState<string | null>(null)
  const [parsedInfo, setParsedInfo] = useState<{ pointsCount: number; isValid: boolean } | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setError(null)
    setParsedInfo(null)
    const files = e.target.files
    if (!files || files.length === 0) return

    const file = files[0]
    if (!file.name.toLowerCase().endsWith('.json')) {
      setError('Calibration file must be a JSON document (.json).')
      return
    }

    // Read and parse to validate
    const reader = new FileReader()
    reader.onload = (event) => {
      try {
        const content = event.target?.result as string
        const json = JSON.parse(content)
        const points = json.points || []
        const hasHomography = Boolean(json.homography_matrix)
        const isValid = (Array.isArray(points) && points.length >= 4) || hasHomography

        if (!isValid) {
          setError('Calibration JSON must contain either a "homography_matrix" or at least 4 "points".')
          return
        }

        setParsedInfo({
          pointsCount: Array.isArray(points) ? points.length : 0,
          isValid: true,
        })
        onFileSelect(file)
      } catch (err) {
        setError(`Failed to parse JSON file: ${err instanceof Error ? err.message : 'Invalid JSON'}`)
      }
    }
    reader.readAsText(file)
  }

  const handleClear = () => {
    setError(null)
    setParsedInfo(null)
    onFileSelect(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <div>
          <label className="text-sm font-medium text-[var(--mp-color-neutral-gray900)]">
            Pitch Calibration File (Optional)
          </label>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)]">
            Provide a 2D camera-to-pitch calibration JSON for tactical metric mapping. If omitted, automated pitch detection is used if supported.
          </p>
        </div>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept=".json,application/json"
        className="hidden"
        onChange={handleFileChange}
        disabled={disabled}
      />

      {!selectedFile ? (
        <div className="flex items-center gap-3">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={disabled}
            leftIcon={<FileJson className="w-4 h-4" />}
            onClick={() => fileInputRef.current?.click()}
          >
            Attach Calibration JSON
          </Button>
          <span className="text-xs text-[var(--mp-color-neutral-gray400)]">
            No calibration file selected (automated mode)
          </span>
        </div>
      ) : (
        <div className="flex items-center justify-between p-3 bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-control)]">
          <div className="flex items-center gap-2.5 min-w-0">
            <FileJson className="w-4 h-4 text-[var(--mp-color-brand-primary)] shrink-0" />
            <div className="min-w-0">
              <span className="text-xs font-medium text-[var(--mp-color-neutral-gray800)] truncate block">
                {selectedFile.name}
              </span>
              <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] flex items-center gap-1.5">
                {formatBytes(selectedFile.size)}
                {parsedInfo && (
                  <>
                    <span>•</span>
                    <span className="text-[var(--mp-color-brand-primary)] inline-flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      Validated ({parsedInfo.pointsCount} points)
                    </span>
                  </>
                )}
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={handleClear}
            disabled={disabled}
            className="text-[var(--mp-color-neutral-gray400)] hover:text-[var(--mp-color-neutral-gray700)] p-1 rounded transition-colors"
            aria-label="Remove calibration file"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 text-xs text-[var(--mp-color-semantic-error)] bg-red-50 p-2.5 rounded border border-red-200">
          <AlertCircle className="w-3.5 h-3.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  )
}
