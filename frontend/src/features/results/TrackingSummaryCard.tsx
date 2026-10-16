import {
  Users,
  CircleDot,
  Layers,
  Clock,
  Compass,
  Zap,
} from 'lucide-react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import type { TrackingSummary, VideoMetadata } from '../../types'
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card'
import { Badge } from '../../components/ui/Badge'
import { formatNumber, formatDuration, formatPercentage } from '../../lib/formatters'

interface TrackingSummaryCardProps {
  summary: TrackingSummary | null
  metadata: VideoMetadata | null
  className?: string
}

export function TrackingSummaryCard({
  summary,
  metadata,
  className = '',
}: TrackingSummaryCardProps) {
  if (!summary) {
    return null
  }

  const teamData = [
    {
      name: 'Team A',
      count: summary.team_a_player_count,
      color: 'var(--mp-color-match-teamA, #2563EB)',
    },
    {
      name: 'Team B',
      count: summary.team_b_player_count,
      color: 'var(--mp-color-match-teamB, #DC2626)',
    },
    {
      name: 'Unknown',
      count: summary.unknown_team_count,
      color: 'var(--mp-color-neutral-gray400, #9CA3AF)',
    },
  ]

  const ballRate =
    summary.frames_processed > 0
      ? (summary.ball_detected_frames / summary.frames_processed) * 100
      : null

  const isCalibrated = summary.calibration_status === 'calibrated'

  return (
    <div className={`space-y-4 ${className}`}>
      {/* Key Metric Tiles */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {/* Observations */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <Layers className="w-3.5 h-3.5" />
            <span>Observations</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {formatNumber(summary.total_observations)}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            in {formatNumber(summary.frames_processed)} frames
          </span>
        </div>

        {/* Players Tracked */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <Users className="w-3.5 h-3.5 text-[var(--mp-color-brand-primary)]" />
            <span>Player Tracks</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {summary.player_tracks}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            ByteTrack unique IDs
          </span>
        </div>

        {/* Ball Detections */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <CircleDot className="w-3.5 h-3.5 text-amber-500" />
            <span>Ball Visible</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {summary.ball_detected_frames} <span className="text-xs font-normal text-[var(--mp-color-neutral-gray500)]">frames</span>
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            {formatPercentage(ballRate)} coverage
          </span>
        </div>

        {/* Video Duration */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <Clock className="w-3.5 h-3.5" />
            <span>Duration</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {formatDuration(summary.duration_seconds ?? metadata?.duration_seconds)}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            {metadata ? `${metadata.fps} fps` : 'match duration'}
          </span>
        </div>

        {/* Pitch Calibration */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <Compass className="w-3.5 h-3.5 text-[var(--mp-color-semantic-info)]" />
            <span>Calibration</span>
          </div>
          <div className="mt-0.5">
            <Badge variant={isCalibrated ? 'success' : 'neutral'}>
              {isCalibrated ? 'Calibrated' : 'Uncalibrated'}
            </Badge>
          </div>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mt-1">
            {summary.reprojection_error
              ? `err: ${summary.reprojection_error.toFixed(2)}m`
              : '2D Homography'}
          </span>
        </div>

        {/* Processing Speed */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <Zap className="w-3.5 h-3.5" />
            <span>Processing Speed</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {summary.processing_fps ? `${summary.processing_fps} fps` : '—'}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            inference throughput
          </span>
        </div>
      </div>

      {/* Team Distribution Breakdown */}
      <Card>
        <CardHeader>
          <CardTitle>Team Assignment Distribution</CardTitle>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Player detections clustered via jersey chromatic features (SigLIP / K-means)
          </p>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-center">
            {/* Real Recharts Distribution */}
            <div className="h-44 md:col-span-2">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={teamData} layout="vertical" margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="name" tick={{ fontSize: 12, fontWeight: 500 }} />
                  <Tooltip
                    formatter={(val) => [formatNumber(Number(val)), 'Detections']}
                    contentStyle={{
                      backgroundColor: 'white',
                      borderColor: '#E5E7EB',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                    {teamData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Breakdown details */}
            <div className="space-y-3 p-4 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] text-xs">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2">
                  <span className="w-3 h-3 rounded-sm bg-[#2563EB]" />
                  <strong className="text-[var(--mp-color-neutral-gray900)]">Team A (Blue)</strong>
                </span>
                <span className="font-mono text-[var(--mp-color-neutral-gray700)]">
                  {formatNumber(summary.team_a_player_count)}
                </span>
              </div>

              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2">
                  <span className="w-3 h-3 rounded-sm bg-[#DC2626]" />
                  <strong className="text-[var(--mp-color-neutral-gray900)]">Team B (Red)</strong>
                </span>
                <span className="font-mono text-[var(--mp-color-neutral-gray700)]">
                  {formatNumber(summary.team_b_player_count)}
                </span>
              </div>

              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2">
                  <span className="w-3 h-3 rounded-sm bg-[#9CA3AF]" />
                  <strong className="text-[var(--mp-color-neutral-gray900)]">Unknown / Referees</strong>
                </span>
                <span className="font-mono text-[var(--mp-color-neutral-gray700)]">
                  {formatNumber(summary.unknown_team_count)}
                </span>
              </div>

              {summary.mapping_coverage !== null && summary.mapping_coverage !== undefined && (
                <div className="pt-2 border-t border-[var(--mp-border-color-default)] flex items-center justify-between">
                  <span className="text-[var(--mp-color-neutral-gray600)]">Mapping Coverage</span>
                  <span className="font-mono font-semibold text-[var(--mp-color-neutral-gray900)]">
                    {formatPercentage(summary.mapping_coverage)}
                  </span>
                </div>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
