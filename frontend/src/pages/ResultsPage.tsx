import { useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import {
  BarChart3,
  Search,
  UploadCloud,
  FileQuestion,
  Compass,
  Activity,
  Zap,
} from 'lucide-react'
import { api } from '../lib/api-client'
import { ApiError } from '../lib/errors'
import { PageHeader } from '../components/layout/PageHeader'
import { Button } from '../components/ui/Button'
import { Card, CardContent } from '../components/ui/Card'
import { LoadingState } from '../components/ui/LoadingState'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { VideoPlayer } from '../components/video/VideoPlayer'
import { TrackingSummaryCard } from '../features/results/TrackingSummaryCard'
import { PitchDiagramSection } from '../features/results/PitchDiagramSection'
import { SpatialAnalyticsSection } from '../features/spatial/SpatialAnalyticsSection'
import { AttackTransitionsSection } from '../features/events/AttackTransitionsSection'
import { ObservationsTable } from '../features/tracking/ObservationsTable'
import { useRecentJobs } from '../hooks/useRecentJobs'

const DEFAULT_SAMPLE_JOB = '2386dabc0ff9491791c8f5b248173f01'

export function ResultsPage() {
  const { jobId: routeJobId } = useParams<{ jobId: string }>()
  const navigate = useNavigate()
  const { jobs } = useRecentJobs()

  const [activeTab, setActiveTab] = useState<
    'video' | 'pitch' | 'spatial' | 'transitions' | 'observations'
  >('video')
  const [manualJobId, setManualJobId] = useState('')

  // Determine which jobId to query: route param -> first completed recent job -> default sample
  const resolvedJobId =
    routeJobId ||
    jobs.find((j) => j.status === 'completed')?.job_id ||
    DEFAULT_SAMPLE_JOB

  // Fetch job results summary & metadata
  const {
    data: results,
    isLoading: resultsLoading,
    error: resultsError,
    refetch: refetchResults,
  } = useQuery({
    queryKey: ['job-results', resolvedJobId],
    queryFn: () => {
      if (!resolvedJobId) throw new Error('No job ID')
      return api.getJobResults(resolvedJobId)
    },
    enabled: Boolean(resolvedJobId),
  })

  // Fetch tracking observations JSON
  const {
    data: observations,
    isLoading: observationsLoading,
    error: observationsError,
  } = useQuery({
    queryKey: ['job-observations', resolvedJobId],
    queryFn: () => {
      if (!resolvedJobId) throw new Error('No job ID')
      return api.getObservations(resolvedJobId)
    },
    enabled: Boolean(resolvedJobId && results?.observations_url),
  })

  const handleJobSelect = (id: string) => {
    if (id) {
      navigate(`/results/${id}`)
    }
  }

  // Handle missing job / expired record
  if (resultsError instanceof ApiError && resultsError.status === 404) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <PageHeader
          title="Analysis Results Not Found"
          breadcrumbs={[
            { label: 'Overview', href: '/' },
            { label: 'Results' },
          ]}
        />
        <Card>
          <CardContent className="py-8">
            <EmptyState
              icon={<FileQuestion className="w-8 h-8 text-[var(--mp-color-neutral-gray400)]" />}
              title={`Job "${resolvedJobId}" Not Found in Server Memory`}
              description="The backend maintains completed job references in-memory for the current process. If the server was recently restarted, previous jobs are no longer active."
              action={
                <div className="flex flex-wrap items-center justify-center gap-3">
                  <Link to={`/results/${DEFAULT_SAMPLE_JOB}`}>
                    <Button size="sm" variant="outline">
                      Load Sample Analysis ({DEFAULT_SAMPLE_JOB.slice(0, 8)}...)
                    </Button>
                  </Link>
                  <Link to="/analyze">
                    <Button size="sm" leftIcon={<UploadCloud className="w-4 h-4" />}>
                      Analyze New Video
                    </Button>
                  </Link>
                </div>
              }
            />
          </CardContent>
        </Card>
      </div>
    )
  }

  // Handle job still processing / 409
  if (resultsError instanceof ApiError && resultsError.status === 409) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <PageHeader
          title="Job Is Still Processing"
          breadcrumbs={[
            { label: 'Overview', href: '/' },
            { label: 'Results' },
          ]}
        />
        <Card>
          <CardContent className="py-8">
            <EmptyState
              title="Analysis is Not Finished Yet"
              description={`Job "${resolvedJobId}" is still queued or being processed by the computer vision models.`}
              action={
                <Link to={`/jobs/${resolvedJobId}`}>
                  <Button size="sm">Go to Job Progress</Button>
                </Link>
              }
            />
          </CardContent>
        </Card>
      </div>
    )
  }

  if (resultsLoading) {
    return (
      <div className="py-16">
        <LoadingState
          title="Loading Analysis Results..."
          message={`Retrieving tracking observations and annotated footage for job ${resolvedJobId}`}
        />
      </div>
    )
  }

  if (resultsError) {
    return (
      <div className="max-w-2xl mx-auto py-12">
        <ErrorState
          title="Failed to Load Results"
          message={resultsError instanceof Error ? resultsError.message : 'Unknown error'}
          onRetry={() => refetchResults()}
        />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Page Header with Job Switcher */}
      <PageHeader
        title="Analysis Results"
        description={`Job ID: ${resolvedJobId}`}
        breadcrumbs={[
          { label: 'Overview', href: '/' },
          { label: 'Results' },
          { label: resolvedJobId.slice(0, 8) + '...' },
        ]}
        actions={
          <div className="flex items-center gap-2">
            {/* Direct Job ID Input */}
            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (manualJobId.trim()) handleJobSelect(manualJobId.trim())
              }}
              className="flex items-center gap-1.5"
            >
              <input
                type="text"
                placeholder="Lookup Job ID..."
                value={manualJobId}
                onChange={(e) => setManualJobId(e.target.value)}
                className="text-xs h-8 px-2.5 rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] bg-white text-[var(--mp-color-neutral-gray800)] w-36 sm:w-48 focus:ring-1 focus:ring-[var(--mp-color-brand-primary)] focus:outline-none"
              />
              <Button type="submit" size="sm" variant="outline" aria-label="Find Job">
                <Search className="w-3.5 h-3.5" />
              </Button>
            </form>

            <Link to="/analyze">
              <Button size="sm" leftIcon={<UploadCloud className="w-3.5 h-3.5" />}>
                New Analysis
              </Button>
            </Link>
          </div>
        }
      />

      {/* Tracking Summary Metrics & Team Chart */}
      {results?.summary && (
        <TrackingSummaryCard
          summary={results.summary}
          metadata={results.metadata}
        />
      )}

      {/* Primary Results Tabs */}
      <div className="border-b border-[var(--mp-border-color-default)] flex items-center gap-6 text-sm font-medium">
        <button
          onClick={() => setActiveTab('video')}
          className={`pb-3 px-1 border-b-2 transition-colors select-none ${
            activeTab === 'video'
              ? 'border-[var(--mp-color-brand-primary)] text-[var(--mp-color-brand-primary)] font-semibold'
              : 'border-transparent text-[var(--mp-color-neutral-gray600)] hover:text-[var(--mp-color-neutral-gray900)]'
          }`}
        >
          Annotated Video
        </button>

        <button
          onClick={() => setActiveTab('pitch')}
          className={`pb-3 px-1 border-b-2 transition-colors select-none flex items-center gap-1.5 ${
            activeTab === 'pitch'
              ? 'border-[var(--mp-color-brand-primary)] text-[var(--mp-color-brand-primary)] font-semibold'
              : 'border-transparent text-[var(--mp-color-neutral-gray600)] hover:text-[var(--mp-color-neutral-gray900)]'
          }`}
        >
          <Compass className="w-4 h-4" />
          <span>2D Pitch Radar</span>
        </button>

        <button
          onClick={() => setActiveTab('spatial')}
          className={`pb-3 px-1 border-b-2 transition-colors select-none flex items-center gap-1.5 ${
            activeTab === 'spatial'
              ? 'border-[var(--mp-color-brand-primary)] text-[var(--mp-color-brand-primary)] font-semibold'
              : 'border-transparent text-[var(--mp-color-neutral-gray600)] hover:text-[var(--mp-color-neutral-gray900)]'
          }`}
        >
          <Activity className="w-4 h-4" />
          <span>Spatial Analytics</span>
        </button>

        <button
          onClick={() => setActiveTab('transitions')}
          className={`pb-3 px-1 border-b-2 transition-colors select-none flex items-center gap-1.5 ${
            activeTab === 'transitions'
              ? 'border-[var(--mp-color-brand-primary)] text-[var(--mp-color-brand-primary)] font-semibold'
              : 'border-transparent text-[var(--mp-color-neutral-gray600)] hover:text-[var(--mp-color-neutral-gray900)]'
          }`}
        >
          <Zap className="w-4 h-4" />
          <span>
            Attack Transitions{' '}
            {results?.events_summary?.total_candidate_events !== undefined
              ? `(${results.events_summary.total_candidate_events})`
              : ''}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('observations')}
          className={`pb-3 px-1 border-b-2 transition-colors select-none flex items-center gap-1.5 ${
            activeTab === 'observations'
              ? 'border-[var(--mp-color-brand-primary)] text-[var(--mp-color-brand-primary)] font-semibold'
              : 'border-transparent text-[var(--mp-color-neutral-gray600)] hover:text-[var(--mp-color-neutral-gray900)]'
          }`}
        >
          <BarChart3 className="w-4 h-4" />
          <span>Tracking Observations ({observations?.length ? observations.length.toLocaleString() : '...'})</span>
        </button>
      </div>

      {/* Tab Contents */}
      {activeTab === 'video' && (
        <div className="space-y-4">
          <VideoPlayer
            src={api.getVideoUrl(resolvedJobId)}
            jobId={resolvedJobId}
            metadata={results?.metadata}
          />
        </div>
      )}

      {activeTab === 'pitch' && (
        <div className="space-y-4">
          <PitchDiagramSection
            jobId={resolvedJobId}
            durationSeconds={results?.summary?.duration_seconds ?? 30.0}
          />
        </div>
      )}

      {activeTab === 'spatial' && (
        <div className="space-y-4">
          <SpatialAnalyticsSection
            jobId={resolvedJobId}
            spatialAnalytics={results?.spatial_analytics}
            onContextUpdated={() => refetchResults()}
          />
        </div>
      )}

      {activeTab === 'transitions' && (
        <div className="space-y-4">
          <AttackTransitionsSection
            jobId={resolvedJobId}
            eventsSummary={results?.events_summary}
          />
        </div>
      )}

      {activeTab === 'observations' && (
        <div className="space-y-4">
          {observationsLoading ? (
            <LoadingState
              title="Loading Tracking Observations..."
              message="Fetching and preparing JSON observation stream..."
            />
          ) : observationsError ? (
            <ErrorState
              title="Could not load observations"
              message={observationsError instanceof Error ? observationsError.message : 'Unknown error'}
            />
          ) : observations && observations.length > 0 ? (
            <ObservationsTable
              observations={observations}
              jobId={resolvedJobId}
            />
          ) : (
            <EmptyState
              title="No Observations Recorded"
              description="The observation file was empty or contains no detections."
            />
          )}
        </div>
      )}
    </div>
  )
}
