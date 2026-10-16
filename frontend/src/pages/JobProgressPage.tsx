import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import {
  CheckCircle2,
  AlertTriangle,
  Clock,
  ArrowRight,
  Activity,
  FileQuestion,
  RefreshCw,
} from 'lucide-react'
import { api } from '../lib/api-client'
import { ApiError } from '../lib/errors'
import { PageHeader } from '../components/layout/PageHeader'
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from '../components/ui/Card'
import { ProgressBar } from '../components/ui/ProgressBar'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { useRecentJobs } from '../hooks/useRecentJobs'
import { formatDurationShort } from '../lib/formatters'

export function JobProgressPage() {
  const { jobId } = useParams<{ jobId: string }>()
  const { updateJobStatus } = useRecentJobs()
  const [elapsedSeconds, setElapsedSeconds] = useState(0)

  // Poll status every 1.5s until completed or failed
  const {
    data: jobStatus,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['job-status', jobId],
    queryFn: () => {
      if (!jobId) throw new Error('No job ID provided')
      return api.getJobStatus(jobId)
    },
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (status === 'completed' || status === 'failed') {
        return false // stop polling
      }
      return 1500
    },
  })

  // Timer for elapsed seconds
  const isRunning = Boolean(jobStatus && jobStatus.status !== 'completed' && jobStatus.status !== 'failed')
  useEffect(() => {
    if (!isRunning) return
    const interval = setInterval(() => {
      setElapsedSeconds((s) => s + 1)
    }, 1000)
    return () => clearInterval(interval)
  }, [isRunning])

  // Sync status into recent jobs
  useEffect(() => {
    if (jobId && jobStatus) {
      updateJobStatus(jobId, jobStatus.status, jobStatus.stage, jobStatus.progress)
    }
  }, [jobId, jobStatus, updateJobStatus])

  if (!jobId) {
    return (
      <EmptyState
        icon={<FileQuestion className="w-8 h-8 text-[var(--mp-color-neutral-gray400)]" />}
        title="No Job Specified"
        description="Please select or upload a video to monitor processing progress."
        action={
          <Link to="/analyze">
            <Button size="sm">Go to Analyze</Button>
          </Link>
        }
      />
    )
  }

  // Handle 404 missing / expired in-memory job
  const isNotFound = error instanceof ApiError && error.status === 404

  if (isNotFound) {
    return (
      <div className="max-w-2xl mx-auto space-y-6">
        <PageHeader
          title="Job Record Unavailable"
          breadcrumbs={[
            { label: 'Overview', href: '/' },
            { label: 'Analyze', href: '/analyze' },
            { label: 'Job Progress' },
          ]}
        />
        <Card>
          <CardContent className="py-8">
            <EmptyState
              icon={<Clock className="w-8 h-8 text-[var(--mp-color-neutral-gray400)]" />}
              title="Job Record Not Found (Expired State)"
              description={`The backend server stores job status in-memory for the current runtime. If the backend process was restarted or the job ID "${jobId}" is invalid, the record is no longer active in memory.`}
              action={
                <div className="flex items-center gap-3">
                  <Link to="/analyze">
                    <Button size="sm">Start New Analysis</Button>
                  </Link>
                  <Button size="sm" variant="outline" onClick={() => refetch()}>
                    Retry Polling
                  </Button>
                </div>
              }
            />
          </CardContent>
        </Card>
      </div>
    )
  }

  const isCompleted = jobStatus?.status === 'completed'
  const isFailed = jobStatus?.status === 'failed'

  const stages = [
    { key: 'queued', label: 'Queued for Processing' },
    { key: 'validating', label: 'Video Stream Validation' },
    { key: 'loading_models', label: 'Loading YOLOv8 & ByteTrack Models' },
    { key: 'team_warmup', label: 'Clustering Jersey Chromatic Features' },
    { key: 'processing', label: 'Tracking & Homography Inference' },
    { key: 'saving_observations', label: 'Serializing Metric Coordinates' },
    { key: 'completed', label: 'Completed' },
  ]

  const getCurrentStageIndex = () => {
    if (!jobStatus) return 0
    if (jobStatus.status === 'completed') return stages.length - 1
    const idx = stages.findIndex((s) => s.key === jobStatus.stage)
    return idx >= 0 ? idx : 4
  }

  const currentStageIndex = getCurrentStageIndex()

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <PageHeader
        title="Processing Match Footage"
        description={`Job ID: ${jobId}`}
        badge={
          jobStatus ? (
            <Badge status={jobStatus.status} />
          ) : (
            <Badge variant="neutral">Connecting...</Badge>
          )
        }
        breadcrumbs={[
          { label: 'Overview', href: '/' },
          { label: 'Analyze', href: '/analyze' },
          { label: 'Job Progress' },
        ]}
      />

      <Card>
        <CardHeader
          action={
            <div className="flex items-center gap-2 text-xs text-[var(--mp-color-neutral-gray500)]">
              <Clock className="w-3.5 h-3.5" />
              <span>Elapsed: {formatDurationShort(elapsedSeconds)}</span>
            </div>
          }
        >
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <CardTitle>Computer Vision Pipeline Status</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5 font-mono">
            UUID: {jobId}
          </p>
        </CardHeader>

        <CardContent className="space-y-6">
          {/* Main Progress Bar */}
          <div className="space-y-2">
            <ProgressBar
              progress={jobStatus?.progress ?? 0}
              stage={jobStatus?.stage}
              status={jobStatus?.status}
            />
          </div>

          {/* Detailed Pipeline Steps */}
          <div className="space-y-2.5 pt-2 border-t border-[var(--mp-border-color-default)]">
            <h4 className="text-xs font-semibold text-[var(--mp-color-neutral-gray800)] uppercase tracking-wider mb-2">
              Execution Stages
            </h4>
            <div className="space-y-2">
              {stages.map((stageItem, index) => {
                const isPast = index < currentStageIndex || isCompleted
                const isCurrent = index === currentStageIndex && !isCompleted && !isFailed

                return (
                  <div
                    key={stageItem.key}
                    className={`flex items-center justify-between p-2.5 rounded-[var(--mp-radius-control)] text-xs border ${
                      isCurrent
                        ? 'bg-[var(--mp-color-brand-primarySubtle)] border-green-200 text-[var(--mp-color-brand-primary)] font-medium'
                        : isPast
                        ? 'bg-white border-transparent text-[var(--mp-color-neutral-gray700)]'
                        : 'bg-white border-transparent text-[var(--mp-color-neutral-gray400)]'
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      {isPast ? (
                        <CheckCircle2 className="w-4 h-4 text-[var(--mp-color-semantic-success)] shrink-0" />
                      ) : isCurrent ? (
                        <RefreshCw className="w-4 h-4 text-[var(--mp-color-brand-primary)] animate-spin shrink-0" />
                      ) : (
                        <span className="w-4 h-4 rounded-full border border-[var(--mp-color-neutral-gray300)] flex items-center justify-center text-[10px] text-[var(--mp-color-neutral-gray400)] shrink-0">
                          {index + 1}
                        </span>
                      )}
                      <span>{stageItem.label}</span>
                    </div>

                    <span className="text-[11px]">
                      {isPast ? 'Done' : isCurrent ? 'In progress' : 'Pending'}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Failure Alert */}
          {isFailed && (
            <div
              role="alert"
              className="p-4 bg-red-50 border border-red-200 text-[var(--mp-color-semantic-error)] rounded-[var(--mp-radius-control)] text-xs space-y-2"
            >
              <div className="flex items-center gap-2 font-semibold">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>Processing Execution Failed</span>
              </div>
              <p className="font-mono text-[11px] bg-red-100/50 p-2 rounded">
                {jobStatus?.error || 'Unknown error occurred in pipeline.'}
              </p>
            </div>
          )}

          {/* Success Banner */}
          {isCompleted && (
            <div className="p-4 bg-[var(--mp-color-brand-primarySubtle)] border border-green-200 rounded-[var(--mp-radius-control)] text-xs flex items-center justify-between gap-4">
              <div className="flex items-center gap-2.5 text-[var(--mp-color-brand-primary)] font-medium">
                <CheckCircle2 className="w-5 h-5 shrink-0" />
                <div>
                  <p className="font-semibold text-sm">Tracking & Analysis Complete</p>
                  <p className="text-[var(--mp-color-neutral-gray600)] text-xs mt-0.5">
                    Annotated video and observations are ready to inspect.
                  </p>
                </div>
              </div>
              <Link to={`/results/${jobId}`}>
                <Button rightIcon={<ArrowRight className="w-4 h-4" />}>
                  View Analysis Results
                </Button>
              </Link>
            </div>
          )}
        </CardContent>

        <CardFooter>
          <div className="text-xs text-[var(--mp-color-neutral-gray500)]">
            {isCompleted ? (
              <span className="text-[var(--mp-color-brand-primary)] font-medium">
                Analysis finished successfully.
              </span>
            ) : isFailed ? (
              <span className="text-[var(--mp-color-semantic-error)] font-medium">
                Job ended with an error.
              </span>
            ) : (
              'Polling backend job status every 1.5 seconds...'
            )}
          </div>

          <div className="flex items-center gap-2">
            {isCompleted ? (
              <Link to={`/results/${jobId}`}>
                <Button rightIcon={<ArrowRight className="w-4 h-4" />}>
                  View Results
                </Button>
              </Link>
            ) : isFailed ? (
              <Link to="/analyze">
                <Button variant="outline">
                  Try Another Video
                </Button>
              </Link>
            ) : (
              <Button size="sm" variant="outline" onClick={() => refetch()} isLoading={isLoading}>
                Refresh Now
              </Button>
            )}
          </div>
        </CardFooter>
      </Card>
    </div>
  )
}
