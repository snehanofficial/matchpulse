import { useState } from 'react'
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  Compass,
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  RotateCcw,
  Save,
  ShieldAlert,
  Edit2,
  X,
} from 'lucide-react'
import type {
  AttackingDirection,
  MatchContextConfig,
  SpatialAnalyticsResult,
  ThirdDistribution,
} from '../../types'
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/EmptyState'
import { api } from '../../lib/api-client'
import { formatNumber, formatPercentage } from '../../lib/formatters'

interface SpatialAnalyticsSectionProps {
  jobId: string
  spatialAnalytics: SpatialAnalyticsResult | null | undefined
  onContextUpdated?: () => void
  className?: string
}

export function SpatialAnalyticsSection({
  jobId,
  spatialAnalytics,
  onContextUpdated,
  className = '',
}: SpatialAnalyticsSectionProps) {
  const [isEditingContext, setIsEditingContext] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  // Form state for editing match context
  const [teamAName, setTeamAName] = useState(spatialAnalytics?.match_context.team_a_name || 'Team A')
  const [teamBName, setTeamBName] = useState(spatialAnalytics?.match_context.team_b_name || 'Team B')
  const [teamADir, setTeamADir] = useState<AttackingDirection>(
    spatialAnalytics?.match_context.team_a_direction || 'left_to_right'
  )
  const [teamBDir, setTeamBDir] = useState<AttackingDirection>(
    spatialAnalytics?.match_context.team_b_direction || 'right_to_left'
  )
  const [selectedTeamFilter, setSelectedTeamFilter] = useState<'all' | 'team_a' | 'team_b'>('all')

  if (!spatialAnalytics) {
    return (
      <Card className={className}>
        <CardContent className="py-8">
          <EmptyState
            icon={<Compass className="w-8 h-8 text-[var(--mp-color-neutral-gray400)]" />}
            title="Spatial Analytics Not Available"
            description="Spatial metrics require valid camera pitch mapping and tracking observations. Automated pitch detection or manual calibration must be active."
          />
        </CardContent>
      </Card>
    )
  }

  const { mapping_quality, team_summaries, player_summaries, ball_summary, match_context } = spatialAnalytics

  const handleSaveContext = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsSaving(true)
    setSaveError(null)

    const updatedContext: MatchContextConfig = {
      ...match_context,
      team_a_name: teamAName.trim() || 'Team A',
      team_b_name: teamBName.trim() || 'Team B',
      team_a_direction: teamADir,
      team_b_direction: teamBDir,
    }

    try {
      await api.updateMatchContext(jobId, updatedContext)
      setIsEditingContext(false)
      if (onContextUpdated) {
        onContextUpdated()
      }
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Failed to update match context')
    } finally {
      setIsSaving(false)
    }
  }

  const handleSwapDirections = () => {
    setTeamADir((prev) => (prev === 'left_to_right' ? 'right_to_left' : 'left_to_right'))
    setTeamBDir((prev) => (prev === 'right_to_left' ? 'left_to_right' : 'right_to_left'))
  }

  // Filtered players
  const filteredPlayers = player_summaries.filter((p) => {
    if (selectedTeamFilter === 'all') return true
    return p.team === selectedTeamFilter
  })

  return (
    <div className={`space-y-6 ${className}`}>
      {/* ── 1. Match Context & Attacking Directions ────────────────────────── */}
      <Card>
        <CardHeader
          action={
            !isEditingContext ? (
              <Button
                size="sm"
                variant="outline"
                leftIcon={<Edit2 className="w-3.5 h-3.5" />}
                onClick={() => {
                  setTeamAName(match_context.team_a_name)
                  setTeamBName(match_context.team_b_name)
                  setTeamADir(match_context.team_a_direction)
                  setTeamBDir(match_context.team_b_direction)
                  setIsEditingContext(true)
                }}
              >
                Configure Match Context
              </Button>
            ) : (
              <Button
                size="sm"
                variant="ghost"
                leftIcon={<X className="w-3.5 h-3.5" />}
                onClick={() => setIsEditingContext(false)}
              >
                Cancel
              </Button>
            )
          }
        >
          <div className="flex items-center gap-2">
            <Compass className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <CardTitle>Match Context & Attacking Direction</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Explicitly configured tactical parameters. Attacking directions are never guessed from jersey colors or camera side.
          </p>
        </CardHeader>

        <CardContent>
          {isEditingContext ? (
            <form onSubmit={handleSaveContext} className="space-y-4 p-4 bg-[var(--mp-color-neutral-gray50)] rounded-lg border border-[var(--mp-border-color-default)]">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Team A Setting */}
                <div className="space-y-2 p-3 bg-white rounded border border-[var(--mp-border-color-default)]">
                  <span className="text-xs font-semibold text-[#2563EB]">Team A Configuration</span>
                  <div>
                    <label className="block text-[11px] font-medium text-[var(--mp-color-neutral-gray700)] mb-1">
                      Team Name
                    </label>
                    <input
                      type="text"
                      value={teamAName}
                      onChange={(e) => setTeamAName(e.target.value)}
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
                      className="w-full text-xs px-2.5 py-1.5 border border-[var(--mp-border-color-default)] rounded focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                    >
                      <option value="left_to_right">Left to Right (towards x=105m)</option>
                      <option value="right_to_left">Right to Left (towards x=0m)</option>
                      <option value="unknown">Unknown / Not Set</option>
                    </select>
                  </div>
                </div>

                {/* Team B Setting */}
                <div className="space-y-2 p-3 bg-white rounded border border-[var(--mp-border-color-default)]">
                  <span className="text-xs font-semibold text-[#DC2626]">Team B Configuration</span>
                  <div>
                    <label className="block text-[11px] font-medium text-[var(--mp-color-neutral-gray700)] mb-1">
                      Team Name
                    </label>
                    <input
                      type="text"
                      value={teamBName}
                      onChange={(e) => setTeamBName(e.target.value)}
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
                      className="w-full text-xs px-2.5 py-1.5 border border-[var(--mp-border-color-default)] rounded focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                    >
                      <option value="right_to_left">Right to Left (towards x=0m)</option>
                      <option value="left_to_right">Left to Right (towards x=105m)</option>
                      <option value="unknown">Unknown / Not Set</option>
                    </select>
                  </div>
                </div>
              </div>

              {saveError && (
                <div className="p-2 text-xs text-red-600 bg-red-50 rounded border border-red-200">
                  {saveError}
                </div>
              )}

              <div className="flex items-center justify-between pt-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  leftIcon={<RotateCcw className="w-3.5 h-3.5" />}
                  onClick={handleSwapDirections}
                >
                  Swap Team Directions
                </Button>

                <Button
                  type="submit"
                  size="sm"
                  isLoading={isSaving}
                  leftIcon={<Save className="w-3.5 h-3.5" />}
                >
                  Save & Recalculate Spatial Analytics
                </Button>
              </div>
            </form>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Team A Display */}
              <div className="flex items-center justify-between p-3.5 rounded-lg border border-[var(--mp-border-color-default)] bg-white">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-[#2563EB]" />
                    <span className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)]">
                      {match_context.team_a_name}
                    </span>
                    <Badge variant="neutral" className="text-[10px]">Team A</Badge>
                  </div>
                  <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray600)]">
                    <span>Attacking Direction:</span>
                    <DirectionBadge direction={match_context.team_a_direction} />
                  </div>
                </div>
                <div className="text-right text-xs text-[var(--mp-color-neutral-gray500)]">
                  <span>Target: {match_context.team_a_direction === 'left_to_right' ? 'x = 105 m' : match_context.team_a_direction === 'right_to_left' ? 'x = 0 m' : 'Unspecified'}</span>
                </div>
              </div>

              {/* Team B Display */}
              <div className="flex items-center justify-between p-3.5 rounded-lg border border-[var(--mp-border-color-default)] bg-white">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-[#DC2626]" />
                    <span className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)]">
                      {match_context.team_b_name}
                    </span>
                    <Badge variant="neutral" className="text-[10px]">Team B</Badge>
                  </div>
                  <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray600)]">
                    <span>Attacking Direction:</span>
                    <DirectionBadge direction={match_context.team_b_direction} />
                  </div>
                </div>
                <div className="text-right text-xs text-[var(--mp-color-neutral-gray500)]">
                  <span>Target: {match_context.team_b_direction === 'right_to_left' ? 'x = 0 m' : match_context.team_b_direction === 'left_to_right' ? 'x = 105 m' : 'Unspecified'}</span>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* ── 2. Mapping Quality & Coverage Diagnostics ──────────────────────── */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {/* Coverage Ratio */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
            <span>Pitch Coverage</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {formatPercentage(mapping_quality.coverage_ratio * 100)}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            {formatNumber(mapping_quality.mapped_observations)} mapped
          </span>
        </div>

        {/* Unmapped Observations */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <HelpCircle className="w-3.5 h-3.5 text-amber-500" />
            <span>Unmapped</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {formatNumber(mapping_quality.unmapped_observations)}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            missing calibration
          </span>
        </div>

        {/* Out of Bounds Observations */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <AlertTriangle className="w-3.5 h-3.5 text-orange-500" />
            <span>Out of Bounds</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {formatNumber(mapping_quality.out_of_bounds_observations)}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            beyond margin limit
          </span>
        </div>

        {/* Discontinuities Rejected */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <ShieldAlert className="w-3.5 h-3.5 text-red-500" />
            <span>Discontinuities</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {formatNumber(mapping_quality.discontinuities_detected)}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            rejected speed jumps
          </span>
        </div>

        {/* Calibration Status */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <Compass className="w-3.5 h-3.5 text-[var(--mp-color-brand-primary)]" />
            <span>Calibration</span>
          </div>
          <p className="text-base font-bold text-[var(--mp-color-neutral-gray900)] capitalize">
            {mapping_quality.calibration_status}
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            {mapping_quality.mean_reprojection_error_meters != null
              ? `±${mapping_quality.mean_reprojection_error_meters.toFixed(2)}m error`
              : 'dynamic keypoints'}
          </span>
        </div>

        {/* Tactical Speed Limit */}
        <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-3.5">
          <div className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray500)] mb-1">
            <Activity className="w-3.5 h-3.5 text-indigo-500" />
            <span>Speed Filter</span>
          </div>
          <p className="text-xl font-bold text-[var(--mp-color-neutral-gray900)]">
            {match_context.max_plausible_speed_mps || 12.5} <span className="text-xs font-normal">m/s</span>
          </p>
          <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
            ~{((match_context.max_plausible_speed_mps || 12.5) * 3.6).toFixed(0)} km/h athletic limit
          </span>
        </div>
      </div>

      {/* ── 3. Team Tactical & Thirds Summaries ─────────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {['team_a', 'team_b'].map((teamKey) => {
          const tSummary = team_summaries[teamKey]
          if (!tSummary) return null
          const isTeamA = teamKey === 'team_a'
          const accentColor = isTeamA ? '#2563EB' : '#DC2626'

          return (
            <Card key={teamKey}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full" style={{ backgroundColor: accentColor }} />
                    <CardTitle>{tSummary.team_name}</CardTitle>
                    <Badge variant="neutral" className="text-[10px]">{isTeamA ? 'Team A' : 'Team B'}</Badge>
                  </div>
                  <DirectionBadge direction={tSummary.attacking_direction} />
                </div>
              </CardHeader>

              <CardContent className="space-y-4">
                {/* Metric Grid */}
                <div className="grid grid-cols-3 gap-2 text-center">
                  <div className="p-2.5 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                    <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mb-0.5">Active Tracks</span>
                    <span className="text-lg font-bold text-[var(--mp-color-neutral-gray900)]">{tSummary.active_player_tracks}</span>
                  </div>

                  <div className="p-2.5 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                    <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mb-0.5">Pitch Centroid</span>
                    <span className="text-xs font-bold text-[var(--mp-color-neutral-gray900)] block">
                      {tSummary.average_centroid_x != null && tSummary.average_centroid_y != null
                        ? `(${tSummary.average_centroid_x}m, ${tSummary.average_centroid_y}m)`
                        : '—'}
                    </span>
                  </div>

                  <div className="p-2.5 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                    <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mb-0.5">Progression</span>
                    <span className="text-base font-bold text-[var(--mp-color-neutral-gray900)]">
                      {tSummary.total_forward_progression_meters != null
                        ? `${tSummary.total_forward_progression_meters > 0 ? '+' : ''}${tSummary.total_forward_progression_meters.toFixed(1)} m`
                        : 'N/A'}
                    </span>
                  </div>
                </div>

                {/* Tactical Third Distribution */}
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs text-[var(--mp-color-neutral-gray700)]">
                    <span className="font-medium">Tactical Third Occupancy</span>
                    <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
                      Def {tSummary.third_distribution.defensive_pct}% • Mid {tSummary.third_distribution.middle_pct}% • Att {tSummary.third_distribution.attacking_pct}%
                    </span>
                  </div>

                  {/* Segmented bar */}
                  <ThirdDistributionBar distribution={tSummary.third_distribution} />
                </div>
              </CardContent>
            </Card>
          )
        })}
      </div>

      {/* ── 4. Ball Movement & Possession Evidence ─────────────────────────── */}
      {ball_summary && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-amber-500" />
                <CardTitle>Match Ball Movement & Detection Evidence</CardTitle>
              </div>
              <Badge
                variant={ball_summary.is_spatially_reliable ? 'success' : 'warning'}
                className="text-[11px]"
              >
                {ball_summary.is_spatially_reliable ? 'Spatially Reliable' : 'Sparse / Uncertain Evidence'}
              </Badge>
            </div>
            <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
              Strict evidence policy: ball displacement and speed are evaluated only when detection and pitch projection are verified.
            </p>
          </CardHeader>

          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mb-0.5">Detected Frames</span>
                <span className="text-base font-bold text-[var(--mp-color-neutral-gray900)]">
                  {ball_summary.detected_frames}
                </span>
                <span className="text-[10px] text-[var(--mp-color-neutral-gray500)] block">
                  ({(ball_summary.mapping_ratio * 100).toFixed(1)}% mapped)
                </span>
              </div>

              <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mb-0.5">Total Travel</span>
                <span className="text-base font-bold text-[var(--mp-color-neutral-gray900)]">
                  {ball_summary.total_distance_meters != null
                    ? `${ball_summary.total_distance_meters.toFixed(1)} m`
                    : 'N/A'}
                </span>
                <span className="text-[10px] text-[var(--mp-color-neutral-gray500)] block">accumulated ground path</span>
              </div>

              <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mb-0.5">Peak Speed</span>
                <span className="text-base font-bold text-[var(--mp-color-neutral-gray900)]">
                  {ball_summary.max_speed_kmh != null
                    ? `${ball_summary.max_speed_kmh.toFixed(1)} km/h`
                    : 'N/A'}
                </span>
                <span className="text-[10px] text-[var(--mp-color-neutral-gray500)] block">
                  {ball_summary.max_speed_mps != null ? `(${ball_summary.max_speed_mps.toFixed(1)} m/s)` : 'no valid interval'}
                </span>
              </div>

              <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
                <span className="text-[11px] text-[var(--mp-color-neutral-gray500)] block mb-0.5">Average Speed</span>
                <span className="text-base font-bold text-[var(--mp-color-neutral-gray900)]">
                  {ball_summary.average_speed_mps != null
                    ? `${(ball_summary.average_speed_mps * 3.6).toFixed(1)} km/h`
                    : 'N/A'}
                </span>
                <span className="text-[10px] text-[var(--mp-color-neutral-gray500)] block">in-play movement</span>
              </div>
            </div>

            {/* Evidence Note */}
            <div className="p-3 bg-amber-50 rounded border border-amber-200 text-xs text-amber-800 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600 mt-0.5" />
              <span>{ball_summary.evidence_notes}</span>
            </div>
          </CardContent>
        </Card>
      )}

      {/* ── 5. Individual Player Spatial Table ──────────────────────────────── */}
      <Card>
        <CardHeader
          action={
            <div className="flex items-center gap-1.5">
              <Button
                size="sm"
                variant={selectedTeamFilter === 'all' ? 'primary' : 'outline'}
                onClick={() => setSelectedTeamFilter('all')}
              >
                All Players ({player_summaries.length})
              </Button>
              <Button
                size="sm"
                variant={selectedTeamFilter === 'team_a' ? 'primary' : 'outline'}
                onClick={() => setSelectedTeamFilter('team_a')}
              >
                {match_context.team_a_name}
              </Button>
              <Button
                size="sm"
                variant={selectedTeamFilter === 'team_b' ? 'primary' : 'outline'}
                onClick={() => setSelectedTeamFilter('team_b')}
              >
                {match_context.team_b_name}
              </Button>
            </div>
          }
        >
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <CardTitle>Player Spatial Profiles & Tactical Progression</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Verified speeds, forward progression, pitch centroids, and third distributions for individual tracking tracks.
          </p>
        </CardHeader>

        <CardContent>
          <div className="overflow-x-auto rounded border border-[var(--mp-border-color-default)]">
            <table className="w-full text-xs text-left">
              <thead className="bg-[var(--mp-color-neutral-gray50)] border-b border-[var(--mp-border-color-default)] text-[var(--mp-color-neutral-gray600)] font-medium">
                <tr>
                  <th className="py-2.5 px-3">Track ID</th>
                  <th className="py-2.5 px-3">Team</th>
                  <th className="py-2.5 px-3">Observations</th>
                  <th className="py-2.5 px-3">Mapped %</th>
                  <th className="py-2.5 px-3">Distance</th>
                  <th className="py-2.5 px-3">Max Speed</th>
                  <th className="py-2.5 px-3">Avg Speed</th>
                  <th className="py-2.5 px-3">Progression</th>
                  <th className="py-2.5 px-3">Centroid (x, y)</th>
                  <th className="py-2.5 px-3">Thirds (Def / Mid / Att)</th>
                  <th className="py-2.5 px-3">Jumps</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--mp-border-color-default)]">
                {filteredPlayers.length === 0 ? (
                  <tr>
                    <td colSpan={11} className="py-6 text-center text-[var(--mp-color-neutral-gray500)]">
                      No tracked players match the selected filter.
                    </td>
                  </tr>
                ) : (
                  filteredPlayers.map((player) => {
                    const isTeamA = player.team === 'team_a'
                    const isTeamB = player.team === 'team_b'

                    return (
                      <tr key={player.track_id} className="hover:bg-[var(--mp-color-neutral-gray50)] transition-colors">
                        <td className="py-2 px-3 font-semibold text-[var(--mp-color-neutral-gray900)]">
                          #{player.track_id}
                        </td>
                        <td className="py-2 px-3">
                          <span
                            className={`inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-medium ${
                              isTeamA
                                ? 'bg-blue-100 text-[#2563EB]'
                                : isTeamB
                                ? 'bg-red-100 text-[#DC2626]'
                                : 'bg-gray-100 text-gray-700'
                            }`}
                          >
                            {isTeamA ? match_context.team_a_name : isTeamB ? match_context.team_b_name : 'Unknown'}
                          </span>
                        </td>
                        <td className="py-2 px-3 text-[var(--mp-color-neutral-gray700)]">
                          {player.observations_count}
                        </td>
                        <td className="py-2 px-3 font-medium text-[var(--mp-color-neutral-gray900)]">
                          {(player.mapping_ratio * 100).toFixed(0)}%
                        </td>
                        <td className="py-2 px-3 text-[var(--mp-color-neutral-gray900)]">
                          {player.total_distance_meters != null
                            ? `${player.total_distance_meters.toFixed(1)} m`
                            : '—'}
                        </td>
                        <td className="py-2 px-3 text-[var(--mp-color-neutral-gray900)]">
                          {player.max_speed_kmh != null
                            ? `${player.max_speed_kmh.toFixed(1)} km/h`
                            : '—'}
                        </td>
                        <td className="py-2 px-3 text-[var(--mp-color-neutral-gray900)]">
                          {player.average_speed_mps != null
                            ? `${(player.average_speed_mps * 3.6).toFixed(1)} km/h`
                            : '—'}
                        </td>
                        <td className="py-2 px-3 font-medium">
                          {player.forward_progression_meters != null ? (
                            <span
                              className={
                                player.forward_progression_meters > 0
                                  ? 'text-emerald-600'
                                  : player.forward_progression_meters < 0
                                  ? 'text-amber-600'
                                  : 'text-gray-600'
                              }
                            >
                              {player.forward_progression_meters > 0 ? '+' : ''}
                              {player.forward_progression_meters.toFixed(1)} m
                            </span>
                          ) : (
                            <span className="text-[var(--mp-color-neutral-gray400)]">—</span>
                          )}
                        </td>
                        <td className="py-2 px-3 text-[var(--mp-color-neutral-gray600)]">
                          {player.centroid_pitch_x != null && player.centroid_pitch_y != null
                            ? `(${player.centroid_pitch_x}m, ${player.centroid_pitch_y}m)`
                            : '—'}
                        </td>
                        <td className="py-2 px-3">
                          <span className="text-[11px] text-[var(--mp-color-neutral-gray600)]">
                            {player.third_distribution.defensive_pct}% / {player.third_distribution.middle_pct}% / {player.third_distribution.attacking_pct}%
                          </span>
                        </td>
                        <td className="py-2 px-3 text-[var(--mp-color-neutral-gray500)]">
                          {player.discontinuities_detected > 0 ? (
                            <span className="text-amber-600 font-medium">
                              {player.discontinuities_detected}
                            </span>
                          ) : (
                            '0'
                          )}
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function DirectionBadge({ direction }: { direction: AttackingDirection }) {
  if (direction === 'left_to_right') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
        <ArrowRight className="w-3 h-3" />
        Left to Right (→)
      </span>
    )
  }
  if (direction === 'right_to_left') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded border border-indigo-200">
        <ArrowLeft className="w-3 h-3" />
        Right to Left (←)
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-gray-600 bg-gray-50 px-2 py-0.5 rounded border border-gray-200">
      <HelpCircle className="w-3 h-3" />
      Unknown
    </span>
  )
}

function ThirdDistributionBar({ distribution }: { distribution: ThirdDistribution }) {
  const { defensive_pct, middle_pct, attacking_pct } = distribution

  return (
    <div className="w-full bg-gray-200 h-3 rounded-full overflow-hidden flex">
      {defensive_pct > 0 && (
        <div
          style={{ width: `${defensive_pct}%` }}
          className="bg-blue-600 h-full transition-all"
          title={`Defensive Third: ${defensive_pct}%`}
        />
      )}
      {middle_pct > 0 && (
        <div
          style={{ width: `${middle_pct}%` }}
          className="bg-slate-400 h-full transition-all"
          title={`Middle Third: ${middle_pct}%`}
        />
      )}
      {attacking_pct > 0 && (
        <div
          style={{ width: `${attacking_pct}%` }}
          className="bg-emerald-500 h-full transition-all"
          title={`Attacking Third: ${attacking_pct}%`}
        />
      )}
    </div>
  )
}
