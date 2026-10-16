import { Link } from 'react-router'
import {
  UploadCloud,
  Layers,
  Users,
  Compass,
  ArrowRight,
  Activity,
  Cpu,
  Clock,
  Trash2,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api-client'
import { useRecentJobs } from '../hooks/useRecentJobs'
import { PageHeader } from '../components/layout/PageHeader'
import { Button } from '../components/ui/Button'
import { Card, CardHeader, CardTitle, CardContent } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { EmptyState } from '../components/ui/EmptyState'
import { formatDate } from '../lib/formatters'

export function OverviewPage() {
  const { jobs, removeJob } = useRecentJobs()

  const { data: health, isLoading: healthLoading } = useQuery({
    queryKey: ['health'],
    queryFn: () => api.getHealth(),
  })

  // Pre-seed with known job if empty so user has immediate access to completed sample
  const sampleJobId = '2386dabc0ff9491791c8f5b248173f01'

  const features = [
    {
      title: 'YOLOv8 Player & Ball Detection',
      description: 'Specialized deep learning models detect players, goalkeepers, referees, and the match ball in high-definition video.',
      icon: Layers,
    },
    {
      title: 'ByteTrack Multi-Object Tracking',
      description: 'Persistent player association across motion blur and occlusions with continuous trajectory tracking.',
      icon: Users,
    },
    {
      title: 'SigLIP Jersey Team Clustering',
      description: 'Zero-shot chromatic feature extraction separating home and away squads with automated jersey color analysis.',
      icon: Activity,
    },
    {
      title: '2D Pitch Homography Mapping',
      description: 'Projects pixel footpoint coordinates to FIFA standard 105 m × 68 m metric tactical coordinates.',
      icon: Compass,
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Football Video Analysis Workstation"
        description="Extract high-precision tracking, team assignments, and 2D tactical pitch coordinates from match footage."
        actions={
          <Link to="/analyze">
            <Button leftIcon={<UploadCloud className="w-4 h-4" />}>
              Analyze Video
            </Button>
          </Link>
        }
      />

      {/* Backend Engine Health Banner */}
      <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-4 flex flex-wrap items-center justify-between gap-4 shadow-[var(--mp-shadow-card)]">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-[var(--mp-color-brand-primarySubtle)] text-[var(--mp-color-brand-primary)] flex items-center justify-center font-bold shrink-0">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)]">
                MatchPulse Core Engine
              </h3>
              {healthLoading ? (
                <span className="text-xs text-[var(--mp-color-neutral-gray400)]">Checking status...</span>
              ) : health?.status === 'ok' ? (
                <Badge variant="success">Engine Online</Badge>
              ) : (
                <Badge variant="error">Engine Offline</Badge>
              )}
            </div>
            <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
              Device:{' '}
              <strong className="text-[var(--mp-color-neutral-gray800)] uppercase">
                {health?.device || 'Unknown'}
              </strong>{' '}
              • Models:{' '}
              <strong className="text-[var(--mp-color-neutral-gray800)]">
                {health?.model_ready ? 'Pretrained Weights Loaded' : 'Weights Missing'}
              </strong>{' '}
              • Version: {health?.version || '0.1.0'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Link to="/calibration">
            <Button size="sm" variant="outline" leftIcon={<Compass className="w-3.5 h-3.5" />}>
              Pitch Calibration
            </Button>
          </Link>
          <Link to="/analyze">
            <Button size="sm" leftIcon={<UploadCloud className="w-3.5 h-3.5" />}>
              New Analysis
            </Button>
          </Link>
        </div>
      </div>

      {/* Recent Analyses Section */}
      <Card>
        <CardHeader
          action={
            <Link to={`/results/${sampleJobId}`}>
              <Button size="sm" variant="ghost" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                Sample Analysis ({sampleJobId.slice(0, 8)}...)
              </Button>
            </Link>
          }
        >
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-[var(--mp-color-neutral-gray600)]" />
            <CardTitle>Recent Analysis Sessions</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Jobs submitted in this session. Completed results can be reviewed or exported.
          </p>
        </CardHeader>

        <CardContent>
          {jobs.length === 0 ? (
            <EmptyState
              title="No recent video analyses yet"
              description="Upload match footage to begin tracking players and ball movements in 2D coordinates."
              action={
                <div className="flex items-center gap-3">
                  <Link to="/analyze">
                    <Button size="sm" leftIcon={<UploadCloud className="w-3.5 h-3.5" />}>
                      Upload First Match Video
                    </Button>
                  </Link>
                  <Link to={`/results/${sampleJobId}`}>
                    <Button size="sm" variant="outline">
                      View Sample Results
                    </Button>
                  </Link>
                </div>
              }
            />
          ) : (
            <div className="divide-y divide-[var(--mp-border-color-default)]">
              {jobs.map((item) => (
                <div
                  key={item.job_id}
                  className="py-3 flex flex-wrap items-center justify-between gap-3 hover:bg-[var(--mp-color-neutral-gray50)] px-2 rounded transition-colors"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-8 h-8 rounded bg-[var(--mp-color-neutral-gray100)] flex items-center justify-center shrink-0">
                      <Activity className="w-4 h-4 text-[var(--mp-color-neutral-gray600)]" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-[var(--mp-color-neutral-gray900)] truncate">
                          {item.filename}
                        </span>
                        <Badge status={item.status} />
                      </div>
                      <span className="text-xs text-[var(--mp-color-neutral-gray500)] font-mono">
                        ID: {item.job_id.slice(0, 12)}... • {formatDate(item.created_at)}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {item.status === 'completed' ? (
                      <Link to={`/results/${item.job_id}`}>
                        <Button size="sm" variant="outline" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                          View Results
                        </Button>
                      </Link>
                    ) : item.status === 'processing' || item.status === 'queued' ? (
                      <Link to={`/jobs/${item.job_id}`}>
                        <Button size="sm" variant="outline">
                          Monitor Progress
                        </Button>
                      </Link>
                    ) : (
                      <Link to="/analyze">
                        <Button size="sm" variant="outline">
                          Retry
                        </Button>
                      </Link>
                    )}

                    <button
                      onClick={() => removeJob(item.job_id)}
                      className="p-1.5 text-[var(--mp-color-neutral-gray400)] hover:text-red-600 rounded transition-colors"
                      title="Remove from session list"
                      aria-label="Remove job"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Platform Features Grid */}
      <div>
        <h3 className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)] mb-3">
          Available Computer Vision Pipeline Features
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {features.map((feat) => {
            const Icon = feat.icon
            return (
              <div
                key={feat.title}
                className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-4 shadow-[var(--mp-shadow-card)]"
              >
                <div className="w-8 h-8 rounded-lg bg-[var(--mp-color-brand-primarySubtle)] text-[var(--mp-color-brand-primary)] flex items-center justify-center mb-3">
                  <Icon className="w-4 h-4" />
                </div>
                <h4 className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)] mb-1">
                  {feat.title}
                </h4>
                <p className="text-xs text-[var(--mp-color-neutral-gray600)] leading-relaxed">
                  {feat.description}
                </p>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
