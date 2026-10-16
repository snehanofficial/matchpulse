import { useState, type ChangeEvent } from 'react'
import { Link } from 'react-router'
import {
  Compass,
  FileJson,
  UploadCloud,
  CheckCircle2,
  AlertTriangle,
  Terminal,
  Download,
} from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Card, CardHeader, CardTitle, CardContent } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import type { PitchCalibration } from '../types'

// Sample calibration from the real diagnostic file in the repo
const SAMPLE_CALIBRATION_JSON: PitchCalibration = {
  points: [
    { pixel_x: 612.38, pixel_y: 169.56, pitch_x: 52.5, pitch_y: 0.0, name: "Center Line Top (KPT_13)" },
    { pixel_x: 619.80, pixel_y: 246.14, pitch_x: 52.5, pitch_y: 25.11, name: "Center Circle Top (KPT_14)" },
    { pixel_x: 630.11, pixel_y: 345.30, pitch_x: 52.5, pitch_y: 42.89, name: "Center Circle Bottom (KPT_15)" },
    { pixel_x: 656.45, pixel_y: 597.89, pitch_x: 52.5, pitch_y: 68.0, name: "Center Line Bottom (KPT_16)" },
    { pixel_x: 403.85, pixel_y: 296.50, pitch_x: 44.49, pitch_y: 34.0, name: "Center Circle Left (KPT_30)" },
    { pixel_x: 843.83, pixel_y: 289.19, pitch_x: 60.51, pitch_y: 34.0, name: "Center Circle Right (KPT_31)" },
  ],
  reprojection_error_meters: 0.38,
  homography_matrix: [
    [0.1390, 0.4671, -28.0607],
    [0.0142, 1.0303, -182.8476],
    [0.000068, 0.00916, 1.0],
  ],
  is_valid: true,
  error_message: null,
  pitch_length_meters: 105.0,
  pitch_width_meters: 68.0,
}

export function CalibrationPage() {
  const [calibrationData, setCalibrationData] = useState<PitchCalibration | null>(SAMPLE_CALIBRATION_JSON)
  const [jsonText, setJsonText] = useState<string>(JSON.stringify(SAMPLE_CALIBRATION_JSON, null, 2))
  const [validationError, setValidationError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>('Pre-loaded sample calibration diagnostics from repository.')

  const handleFileUpload = (e: ChangeEvent<HTMLInputElement>) => {
    setValidationError(null)
    setSuccessMsg(null)
    const file = e.target.files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = (event) => {
      try {
        const text = event.target?.result as string
        setJsonText(text)
        const parsed = JSON.parse(text)
        validateAndSet(parsed)
      } catch (err) {
        setValidationError(`Invalid JSON syntax: ${err instanceof Error ? err.message : 'Parse error'}`)
        setCalibrationData(null)
      }
    }
    reader.readAsText(file)
  }

  const validateAndSet = (data: unknown) => {
    if (typeof data !== 'object' || data === null) {
      setValidationError('Calibration must be a valid JSON object.')
      setCalibrationData(null)
      return
    }

    const obj = data as Record<string, unknown>
    const points = obj.points
    const homography = obj.homography_matrix

    const hasValidPoints = Array.isArray(points) && points.length >= 4
    const hasValidH = Array.isArray(homography) && homography.length === 3

    if (!hasValidPoints && !hasValidH) {
      setValidationError(
        'Calibration requires either a 3×3 "homography_matrix" or at least 4 corresponding "points" with pixel and pitch coordinates.'
      )
      setCalibrationData(null)
      return
    }

    const cal: PitchCalibration = {
      points: Array.isArray(points) ? points : [],
      reprojection_error_meters: typeof obj.reprojection_error_meters === 'number' ? obj.reprojection_error_meters : null,
      homography_matrix: Array.isArray(homography) ? (homography as number[][]) : null,
      is_valid: true,
      error_message: null,
      pitch_length_meters: typeof obj.pitch_length_meters === 'number' ? obj.pitch_length_meters : 105.0,
      pitch_width_meters: typeof obj.pitch_width_meters === 'number' ? obj.pitch_width_meters : 68.0,
    }

    setCalibrationData(cal)
    setValidationError(null)
    setSuccessMsg(`Successfully validated calibration with ${cal.points.length} correspondence points.`)
  }

  const handleDownloadJson = () => {
    if (!calibrationData) return
    const blob = new Blob([JSON.stringify(calibrationData, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'pitch_calibration.json'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Pitch Calibration & Tactical Mapping"
        description="Inspect camera homography matrices, landmark correspondences, and FIFA 105 m × 68 m pitch coordinate geometry."
        breadcrumbs={[
          { label: 'Overview', href: '/' },
          { label: 'Pitch Calibration' },
        ]}
        actions={
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              leftIcon={<Download className="w-3.5 h-3.5" />}
              onClick={handleDownloadJson}
              disabled={!calibrationData}
            >
              Export JSON
            </Button>
            <Link to="/analyze">
              <Button size="sm" leftIcon={<UploadCloud className="w-3.5 h-3.5" />}>
                Use in Analysis
              </Button>
            </Link>
          </div>
        }
      />

      {/* Coordinate System Standards Banner */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Compass className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <CardTitle>Canonical Pitch Coordinate Specifications</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            FIFA standard reference frame used across all 2D tactical maps and tracking observations
          </p>
        </CardHeader>

        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-1">
              <strong className="text-[var(--mp-color-neutral-gray900)] block">Origin (0.0 m, 0.0 m)</strong>
              <p className="text-[var(--mp-color-neutral-gray600)]">
                Located at the top-left corner flag of the football pitch when viewing horizontally.
              </p>
            </div>

            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-1">
              <strong className="text-[var(--mp-color-neutral-gray900)] block">Length × Width (105 m × 68 m)</strong>
              <p className="text-[var(--mp-color-neutral-gray600)]">
                X-axis: 0.0 m to 105.0 m along touchlines. Y-axis: 0.0 m to 68.0 m along goal lines.
              </p>
            </div>

            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-1">
              <strong className="text-[var(--mp-color-neutral-gray900)] block">Normalized Coordinates [0.0..1.0]</strong>
              <p className="text-[var(--mp-color-neutral-gray600)]">
                x_norm = pitch_x / 105.0, y_norm = pitch_y / 68.0. Dimensionless tactical space.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Calibration Inspector & Validator */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Input & Validator */}
        <Card>
          <CardHeader>
            <CardTitle>Calibration File Inspector</CardTitle>
            <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
              Upload an existing calibration JSON or inspect sample points
            </p>
          </CardHeader>

          <CardContent className="space-y-4">
            <div className="flex items-center gap-3">
              <label className="cursor-pointer">
                <input
                  type="file"
                  accept=".json,application/json"
                  className="hidden"
                  onChange={handleFileUpload}
                />
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  leftIcon={<FileJson className="w-3.5 h-3.5" />}
                  onClick={(e) => {
                    const input = e.currentTarget.parentElement?.querySelector('input')
                    input?.click()
                  }}
                >
                  Upload Calibration JSON
                </Button>
              </label>

              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => {
                  setCalibrationData(SAMPLE_CALIBRATION_JSON)
                  setJsonText(JSON.stringify(SAMPLE_CALIBRATION_JSON, null, 2))
                  setValidationError(null)
                  setSuccessMsg('Reset to sample calibration from repository.')
                }}
              >
                Reset to Sample
              </Button>
            </div>

            {/* Validation Feedback */}
            {successMsg && (
              <div className="flex items-center gap-2 p-2.5 bg-green-50 border border-green-200 text-xs text-[var(--mp-color-brand-primary)] rounded">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{successMsg}</span>
              </div>
            )}

            {validationError && (
              <div className="flex items-center gap-2 p-2.5 bg-red-50 border border-red-200 text-xs text-[var(--mp-color-semantic-error)] rounded">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{validationError}</span>
              </div>
            )}

            {/* Raw JSON View */}
            <div>
              <label className="block text-xs font-medium text-[var(--mp-color-neutral-gray700)] mb-1">
                JSON Document
              </label>
              <textarea
                value={jsonText}
                rows={12}
                onChange={(e) => {
                  setJsonText(e.target.value)
                  try {
                    const p = JSON.parse(e.target.value)
                    validateAndSet(p)
                  } catch {
                    // typing in progress
                  }
                }}
                className="w-full text-xs font-mono p-3 bg-[var(--mp-color-neutral-gray50)] border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-control)] focus:ring-2 focus:ring-[var(--mp-color-brand-primary)] focus:outline-none"
              />
            </div>
          </CardContent>
        </Card>

        {/* Calibration Diagnostics & Points Table */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Calibration Diagnostics</CardTitle>
                {calibrationData?.is_valid ? (
                  <Badge variant="success">Valid Calibration</Badge>
                ) : (
                  <Badge variant="error">Invalid</Badge>
                )}
              </div>
            </CardHeader>

            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                  <span className="text-[var(--mp-color-neutral-gray500)] block">Correspondence Points</span>
                  <strong className="text-base font-semibold text-[var(--mp-color-neutral-gray900)]">
                    {calibrationData?.points.length ?? 0}
                  </strong>
                </div>

                <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                  <span className="text-[var(--mp-color-neutral-gray500)] block">Reprojection Error</span>
                  <strong className="text-base font-semibold text-[var(--mp-color-neutral-gray900)]">
                    {calibrationData?.reprojection_error_meters
                      ? `${calibrationData.reprojection_error_meters.toFixed(2)} m`
                      : '—'}
                  </strong>
                </div>
              </div>

              {/* 3x3 Homography Matrix Preview */}
              {calibrationData?.homography_matrix && (
                <div>
                  <span className="text-xs font-medium text-[var(--mp-color-neutral-gray700)] block mb-1">
                    3×3 Homography Matrix (Pixel → Pitch Meters)
                  </span>
                  <div className="p-2.5 bg-[var(--mp-color-neutral-gray50)] border border-[var(--mp-border-color-default)] rounded font-mono text-[11px] space-y-1">
                    {calibrationData.homography_matrix.map((row, rIdx) => (
                      <div key={rIdx} className="flex justify-between text-[var(--mp-color-neutral-gray800)]">
                        {row.map((val, cIdx) => (
                          <span key={cIdx} className="w-1/3 text-center">
                            {val.toFixed(5)}
                          </span>
                        ))}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Points Correspondence Table */}
              {calibrationData?.points && calibrationData.points.length > 0 && (
                <div>
                  <span className="text-xs font-medium text-[var(--mp-color-neutral-gray700)] block mb-1">
                    Correspondence Landmarks
                  </span>
                  <div className="max-h-48 overflow-y-auto border border-[var(--mp-border-color-default)] rounded">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-[var(--mp-color-neutral-gray100)] text-[var(--mp-color-neutral-gray600)] sticky top-0">
                        <tr>
                          <th className="p-2 font-medium">Landmark</th>
                          <th className="p-2 font-medium">Pixel (X, Y)</th>
                          <th className="p-2 font-medium">Pitch (X, Y)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--mp-border-color-default)] font-mono text-[11px]">
                        {calibrationData.points.map((pt, idx) => (
                          <tr key={idx} className="hover:bg-white">
                            <td className="p-2 font-sans font-medium text-[var(--mp-color-neutral-gray800)]">
                              {pt.name || `Point ${idx + 1}`}
                            </td>
                            <td className="p-2 text-[var(--mp-color-neutral-gray600)]">
                              ({pt.pixel_x.toFixed(1)}, {pt.pixel_y.toFixed(1)})
                            </td>
                            <td className="p-2 text-[var(--mp-color-brand-primary)] font-semibold">
                              ({pt.pitch_x.toFixed(1)}m, {pt.pitch_y.toFixed(1)}m)
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* CLI & Automated Pitch Detection Info */}
          <div className="p-4 bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] space-y-2 text-xs text-[var(--mp-color-neutral-gray600)] shadow-[var(--mp-shadow-card)]">
            <div className="flex items-center gap-2 font-semibold text-[var(--mp-color-neutral-gray800)]">
              <Terminal className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
              <span>Offline Calibration Generator CLI</span>
            </div>
            <p className="text-[11px] leading-relaxed">
              Automated calibration keypoints are detected on the server using the YOLO pitch keypoint model. For custom viewpoint calibration, run the interactive calibration utility:
            </p>
            <pre className="p-2.5 bg-[var(--mp-color-neutral-gray100)] text-[var(--mp-color-neutral-gray900)] rounded font-mono text-[11px] overflow-x-auto">
              python scripts/calibrate_pitch.py --video data/samples/08fd33_0.mp4 --frame-idx 250
            </pre>
          </div>
        </div>
      </div>
    </div>
  )
}
