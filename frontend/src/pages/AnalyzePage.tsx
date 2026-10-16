import { useState } from 'react'
import { useNavigate } from 'react-router'
import { CheckCircle2, AlertTriangle, ArrowRight, Info } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { VideoDropzone } from '../components/video/VideoDropzone'
import { CalibrationPicker } from '../features/analysis/CalibrationPicker'
import { api } from '../lib/api-client'
import { parseErrorMessage } from '../lib/errors'
import { useRecentJobs } from '../hooks/useRecentJobs'

export function AnalyzePage() {
  const navigate = useNavigate()
  const { addJob } = useRecentJobs()

  const [videoFile, setVideoFile] = useState<File | null>(null)
  const [calibrationFile, setCalibrationFile] = useState<File | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!videoFile || isSubmitting) return

    setIsSubmitting(true)
    setErrorMessage(null)

    try {
      const response = await api.createJob(videoFile, calibrationFile)

      // Store in session recent jobs
      addJob({
        job_id: response.job_id,
        filename: videoFile.name,
        status: response.status,
        progress: 0,
        stage: 'queued',
      })

      // Navigate to dedicated job progress page
      navigate(`/jobs/${response.job_id}`)
    } catch (err) {
      setErrorMessage(parseErrorMessage(err))
      setIsSubmitting(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <PageHeader
        title="Analyze Football Video"
        description="Upload broadcast or tactical video to run player detection, multi-object tracking, team assignment, and metric pitch projection."
        breadcrumbs={[
          { label: 'Overview', href: '/' },
          { label: 'Analyze Video' },
        ]}
      />

      <form onSubmit={handleSubmit}>
        <Card>
          <CardHeader>
            <CardTitle>Video Footage & Calibration Input</CardTitle>
            <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
              Select match footage to process. Calibration JSON is optional and enables 2D pitch coordinates.
            </p>
          </CardHeader>

          <CardContent className="space-y-6">
            {/* Video File Dropzone */}
            <div>
              <label className="block text-sm font-medium text-[var(--mp-color-neutral-gray900)] mb-2">
                Match Video Footage <span className="text-[var(--mp-color-semantic-error)]">*</span>
              </label>
              <VideoDropzone
                selectedFile={videoFile}
                onFileSelect={setVideoFile}
                disabled={isSubmitting}
              />
            </div>

            {/* Calibration Picker */}
            <div className="pt-4 border-t border-[var(--mp-border-color-default)]">
              <CalibrationPicker
                selectedFile={calibrationFile}
                onFileSelect={setCalibrationFile}
                disabled={isSubmitting}
              />
            </div>

            {/* Pipeline Configuration Parameters Details */}
            <div className="p-4 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-2 text-xs text-[var(--mp-color-neutral-gray600)]">
              <div className="flex items-center gap-2 font-semibold text-[var(--mp-color-neutral-gray800)]">
                <Info className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
                <span>Backend Execution Pipeline Settings</span>
              </div>
              <ul className="list-disc list-inside space-y-1 pl-1 text-[11px]">
                <li>
                  <strong>Object Detection:</strong> YOLOv8 football player and ball models (inference width: 1280px).
                </li>
                <li>
                  <strong>Multi-Object Tracking:</strong> ByteTrack with 30-frame persistent trajectory trails.
                </li>
                <li>
                  <strong>Team Classification:</strong> 2-second warm-up clustering player jerseys into Team A / Team B.
                </li>
                <li>
                  <strong>Tactical Coordinates:</strong> Canonical FIFA 105.0 m × 68.0 m coordinate space with bottom-center anchor projections.
                </li>
              </ul>
            </div>

            {/* Error Message */}
            {errorMessage && (
              <div
                role="alert"
                className="flex items-start gap-2.5 p-3.5 bg-red-50 border border-red-200 text-[var(--mp-color-semantic-error)] rounded-[var(--mp-radius-control)] text-xs"
              >
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <div className="min-w-0">
                  <span className="font-semibold block mb-0.5">Submission Failed</span>
                  <span>{errorMessage}</span>
                </div>
              </div>
            )}
          </CardContent>

          <CardFooter>
            <div className="text-xs text-[var(--mp-color-neutral-gray500)]">
              {videoFile ? (
                <span className="inline-flex items-center gap-1.5 text-[var(--mp-color-brand-primary)] font-medium">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Ready for queue submission
                </span>
              ) : (
                'Please select a video file before initiating analysis.'
              )}
            </div>

            <Button
              type="submit"
              disabled={!videoFile || isSubmitting}
              isLoading={isSubmitting}
              rightIcon={<ArrowRight className="w-4 h-4" />}
            >
              {isSubmitting ? 'Uploading & Starting...' : 'Start Tracking Pipeline'}
            </Button>
          </CardFooter>
        </Card>
      </form>
    </div>
  )
}
