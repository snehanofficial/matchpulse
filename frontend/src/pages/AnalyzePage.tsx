import { useState } from 'react'
import { useNavigate } from 'react-router'
import { CheckCircle2, AlertTriangle, ArrowRight, Info, RotateCcw } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { VideoDropzone } from '../components/video/VideoDropzone'
import { CalibrationPicker } from '../features/analysis/CalibrationPicker'
import { api } from '../lib/api-client'
import { parseErrorMessage } from '../lib/errors'
import { useRecentJobs } from '../hooks/useRecentJobs'
import type { AttackingDirection, MatchContextConfig } from '../types'

export function AnalyzePage() {
  const navigate = useNavigate()
  const { addJob } = useRecentJobs()

  const [videoFile, setVideoFile] = useState<File | null>(null)
  const [calibrationFile, setCalibrationFile] = useState<File | null>(null)
  const [teamAName, setTeamAName] = useState('Team A')
  const [teamBName, setTeamBName] = useState('Team B')
  const [teamADir, setTeamADir] = useState<AttackingDirection>('left_to_right')
  const [teamBDir, setTeamBDir] = useState<AttackingDirection>('right_to_left')
  const [showMatchContext, setShowMatchContext] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!videoFile || isSubmitting) return

    setIsSubmitting(true)
    setErrorMessage(null)

    const matchContext: MatchContextConfig = {
      team_a_name: teamAName.trim() || 'Team A',
      team_b_name: teamBName.trim() || 'Team B',
      team_a_direction: teamADir,
      team_b_direction: teamBDir,
    }

    try {
      const response = await api.createJob(videoFile, calibrationFile, matchContext)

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

            {/* Match Context & Attacking Directions Configuration */}
            <div className="pt-4 border-t border-[var(--mp-border-color-default)] space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <label className="block text-sm font-medium text-[var(--mp-color-neutral-gray900)]">
                    Match Context & Attacking Directions (Optional)
                  </label>
                  <p className="text-xs text-[var(--mp-color-neutral-gray500)]">
                    Define teams and pitch attacking directions for tactical progression and spatial analytics.
                  </p>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowMatchContext(!showMatchContext)}
                >
                  {showMatchContext ? 'Hide Settings' : 'Configure Context'}
                </Button>
              </div>

              {showMatchContext && (
                <div className="p-4 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {/* Team A */}
                    <div className="space-y-2 p-3 bg-white rounded border border-[var(--mp-border-color-default)]">
                      <span className="text-xs font-semibold text-[#2563EB]">Team A</span>
                      <div>
                        <label className="block text-[11px] font-medium text-[var(--mp-color-neutral-gray700)] mb-1">
                          Team Name
                        </label>
                        <input
                          type="text"
                          value={teamAName}
                          onChange={(e) => setTeamAName(e.target.value)}
                          disabled={isSubmitting}
                          className="w-full text-xs px-2.5 py-1.5 border border-[var(--mp-border-color-default)] rounded focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-medium text-[var(--mp-color-neutral-gray700)] mb-1">
                          Attacking Direction
                        </label>
                        <select
                          value={teamADir}
                          onChange={(e) => setTeamADir(e.target.value as AttackingDirection)}
                          disabled={isSubmitting}
                          className="w-full text-xs px-2.5 py-1.5 border border-[var(--mp-border-color-default)] rounded focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                        >
                          <option value="left_to_right">Left to Right (towards x=105m)</option>
                          <option value="right_to_left">Right to Left (towards x=0m)</option>
                          <option value="unknown">Unknown</option>
                        </select>
                      </div>
                    </div>

                    {/* Team B */}
                    <div className="space-y-2 p-3 bg-white rounded border border-[var(--mp-border-color-default)]">
                      <span className="text-xs font-semibold text-[#DC2626]">Team B</span>
                      <div>
                        <label className="block text-[11px] font-medium text-[var(--mp-color-neutral-gray700)] mb-1">
                          Team Name
                        </label>
                        <input
                          type="text"
                          value={teamBName}
                          onChange={(e) => setTeamBName(e.target.value)}
                          disabled={isSubmitting}
                          className="w-full text-xs px-2.5 py-1.5 border border-[var(--mp-border-color-default)] rounded focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-medium text-[var(--mp-color-neutral-gray700)] mb-1">
                          Attacking Direction
                        </label>
                        <select
                          value={teamBDir}
                          onChange={(e) => setTeamBDir(e.target.value as AttackingDirection)}
                          disabled={isSubmitting}
                          className="w-full text-xs px-2.5 py-1.5 border border-[var(--mp-border-color-default)] rounded focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                        >
                          <option value="right_to_left">Right to Left (towards x=0m)</option>
                          <option value="left_to_right">Left to Right (towards x=105m)</option>
                          <option value="unknown">Unknown</option>
                        </select>
                      </div>
                    </div>
                  </div>

                  <div className="flex justify-end">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      leftIcon={<RotateCcw className="w-3.5 h-3.5" />}
                      onClick={() => {
                        setTeamADir((prev) => (prev === 'left_to_right' ? 'right_to_left' : 'left_to_right'))
                        setTeamBDir((prev) => (prev === 'right_to_left' ? 'left_to_right' : 'right_to_left'))
                      }}
                    >
                      Swap Attacking Directions
                    </Button>
                  </div>
                </div>
              )}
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
