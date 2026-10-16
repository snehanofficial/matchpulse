import { useState, useEffect, useMemo } from 'react'
import {
  Zap,
  ArrowRight,
  AlertTriangle,
  CheckCircle2,
  Clock,
  TrendingUp,
  Shield,
  Layers,
  ChevronRight,
  X,
  RefreshCw,
  SlidersHorizontal,
  Film,
  CheckSquare,
  Square,
} from 'lucide-react'
import type {
  AttackTransitionEvent,
  ConfidenceLevel,
  EventDetectionSummary,
  EventType,
  ReplayMetadata,
} from '../../types'
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/EmptyState'
import { LoadingState } from '../../components/ui/LoadingState'
import { ErrorState } from '../../components/ui/ErrorState'
import { api } from '../../lib/api-client'
import { formatNumber, formatPercentage } from '../../lib/formatters'
import { ReplaysGallery } from './ReplaysGallery'

interface AttackTransitionsSectionProps {
  jobId: string
  eventsSummary?: EventDetectionSummary | null
  className?: string
}

export function AttackTransitionsSection({
  jobId,
  eventsSummary: initialSummary,
  className = '',
}: AttackTransitionsSectionProps) {
  const [events, setEvents] = useState<AttackTransitionEvent[]>([])
  const [summary, setSummary] = useState<EventDetectionSummary | null>(initialSummary || null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Replay State
  const [replays, setReplays] = useState<ReplayMetadata[]>([])
  const [selectedEventIds, setSelectedEventIds] = useState<Set<string>>(new Set())
  const [preRollSeconds, setPreRollSeconds] = useState(3.0)
  const [postRollSeconds, setPostRollSeconds] = useState(4.0)
  const [includeRadar, setIncludeRadar] = useState(true)
  const [isGenerating, setIsGenerating] = useState(false)
  const [generationError, setGenerationError] = useState<string | null>(null)

  // Filters & Sorting
  const [typeFilter, setTypeFilter] = useState<string>('all')
  const [teamFilter, setTeamFilter] = useState<string>('all')
  const [confidenceFilter, setConfidenceFilter] = useState<string>('all')
  const [sortBy, setSortBy] = useState<'time_asc' | 'time_desc' | 'confidence_desc'>('time_asc')

  // Selected event for detail drawer
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null)

  const fetchReplays = async () => {
    try {
      const res = await api.getReplays(jobId)
      setReplays(res.replays)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    fetchReplays()
  }, [jobId])

  // Poll replays if any in queued or processing
  useEffect(() => {
    const hasActive = replays.some(
      (r) => r.status === 'queued' || r.status === 'processing'
    )
    if (!hasActive) return
    const timer = setInterval(() => {
      fetchReplays()
    }, 2000)
    return () => clearInterval(timer)
  }, [replays, jobId])

  const toggleSelectEvent = (eventId: string) => {
    setSelectedEventIds((prev) => {
      const next = new Set(prev)
      if (next.has(eventId)) next.delete(eventId)
      else next.add(eventId)
      return next
    })
  }

  const selectAllFiltered = () => {
    setSelectedEventIds(new Set(filteredEvents.map((e) => e.event_id)))
  }

  const clearSelection = () => {
    setSelectedEventIds(new Set())
  }

  const handleGenerate = async (eventIdsToGenerate?: string[]) => {
    const ids = eventIdsToGenerate || Array.from(selectedEventIds)
    if (ids.length === 0) return
    setIsGenerating(true)
    setGenerationError(null)
    try {
      await api.generateReplays(jobId, {
        event_ids: ids,
        pre_roll_seconds: preRollSeconds,
        post_roll_seconds: postRollSeconds,
        include_radar: includeRadar,
      })
      await fetchReplays()
      setSelectedEventIds((prev) => {
        const next = new Set(prev)
        ids.forEach((id) => next.delete(id))
        return next
      })
    } catch (err) {
      setGenerationError(err instanceof Error ? err.message : 'Failed to generate replays')
    } finally {
      setIsGenerating(false)
    }
  }

  const handleDeleteReplay = async (replayId: string) => {
    await api.deleteReplay(jobId, replayId)
    await fetchReplays()
  }

  const handleRetryReplay = async (eventId: string, withRadar: boolean) => {
    await api.generateReplays(jobId, {
      event_ids: [eventId],
      pre_roll_seconds: preRollSeconds,
      post_roll_seconds: postRollSeconds,
      include_radar: withRadar,
    })
    await fetchReplays()
  }

  const fetchEvents = async () => {
    setLoading(true)
    setError(null)
    try {
      const summaryPromise = initialSummary
        ? Promise.resolve(initialSummary)
        : api.getEventsSummary
        ? Promise.resolve(api.getEventsSummary(jobId)).catch(() => null)
        : Promise.resolve(null)

      const [eventsData, summaryData] = await Promise.all([
        api.getEvents(jobId),
        summaryPromise,
      ])
      setEvents(eventsData)
      if (summaryData) {
        setSummary(summaryData)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load attack transitions')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchEvents()
  }, [jobId])

  const getStartSec = (ev: AttackTransitionEvent) => ev.start_seconds ?? ev.start_timestamp ?? 0
  const getEndSec = (ev: AttackTransitionEvent) => ev.end_seconds ?? ev.end_timestamp ?? 0

  // Filtered and sorted events
  const filteredEvents = useMemo(() => {
    return events
      .filter((ev) => {
        if (typeFilter !== 'all' && ev.event_type !== typeFilter) return false
        if (teamFilter !== 'all' && ev.team !== teamFilter) return false
        if (confidenceFilter !== 'all' && ev.confidence_level !== confidenceFilter) return false
        return true
      })
      .sort((a, b) => {
        if (sortBy === 'time_asc') return getStartSec(a) - getStartSec(b)
        if (sortBy === 'time_desc') return getStartSec(b) - getStartSec(a)
        return b.confidence_score - a.confidence_score
      })
  }, [events, typeFilter, teamFilter, confidenceFilter, sortBy])

  const selectedEvent = useMemo(() => {
    return events.find((ev) => ev.event_id === selectedEventId) || null
  }, [events, selectedEventId])

  if (loading) {
    return (
      <Card className={className}>
        <CardContent className="py-12">
          <LoadingState
            title="Analyzing Attack Transitions..."
            message="Evaluating team possession, directional ball velocity, and attacking-third entries..."
          />
        </CardContent>
      </Card>
    )
  }

  if (error) {
    return (
      <Card className={className}>
        <CardContent className="py-12">
          <ErrorState
            title="Failed to Load Attack Transitions"
            message={error}
            onRetry={fetchEvents}
          />
        </CardContent>
      </Card>
    )
  }

  const getTypeLabel = (type: EventType) => {
    switch (type) {
      case 'candidate_control_change':
        return 'Control Change'
      case 'rapid_forward_progression':
        return 'Forward Progression'
      case 'attacking_third_entry':
        return 'Attacking-Third Entry'
      case 'combined_attack_transition':
        return 'Combined Transition'
      default:
        return type
    }
  }

  const getTypeBadgeVariant = (type: EventType): 'info' | 'success' | 'warning' | 'neutral' => {
    switch (type) {
      case 'combined_attack_transition':
        return 'success'
      case 'candidate_control_change':
        return 'warning'
      case 'rapid_forward_progression':
        return 'info'
      case 'attacking_third_entry':
        return 'neutral'
      default:
        return 'neutral'
    }
  }

  const getConfidenceBadgeVariant = (level: ConfidenceLevel): 'success' | 'warning' | 'neutral' => {
    switch (level) {
      case 'high':
        return 'success'
      case 'medium':
        return 'warning'
      case 'low':
        return 'neutral'
    }
  }

  return (
    <div className={`space-y-6 ${className}`}>
      {/* Overview Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-[var(--mp-color-neutral-gray500)] uppercase tracking-wider">
                Candidate Transitions
              </div>
              <div className="text-2xl font-bold text-[var(--mp-color-neutral-gray900)] mt-1">
                {summary?.total_events ?? summary?.total_candidate_events ?? events.length}
              </div>
            </div>
            <div className="w-10 h-10 rounded-full bg-[var(--mp-color-brand-primary-light)] flex items-center justify-center text-[var(--mp-color-brand-primary)]">
              <Zap className="w-5 h-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-[var(--mp-color-neutral-gray500)] uppercase tracking-wider">
                Combined Transitions
              </div>
              <div className="text-2xl font-bold text-[var(--mp-color-neutral-gray900)] mt-1">
                {summary?.events_by_type?.combined_attack_transition ??
                  events.filter((e) => e.event_type === 'combined_attack_transition').length}
              </div>
            </div>
            <div className="w-10 h-10 rounded-full bg-emerald-50 flex items-center justify-center text-emerald-600">
              <TrendingUp className="w-5 h-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-[var(--mp-color-neutral-gray500)] uppercase tracking-wider">
                Ball Usability Ratio
              </div>
              <div className="text-2xl font-bold text-[var(--mp-color-neutral-gray900)] mt-1">
                {summary?.usable_ball_frame_pct !== undefined
                  ? `${summary.usable_ball_frame_pct.toFixed(1)}%`
                  : formatPercentage(summary?.usable_ball_frame_ratio ?? 0)}
              </div>
            </div>
            <div className="w-10 h-10 rounded-full bg-amber-50 flex items-center justify-center text-amber-600">
              <Layers className="w-5 h-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-[var(--mp-color-neutral-gray500)] uppercase tracking-wider">
                Mapping Coverage
              </div>
              <div className="text-2xl font-bold text-[var(--mp-color-neutral-gray900)] mt-1">
                {summary?.mapping_coverage_pct !== undefined
                  ? `${summary.mapping_coverage_pct.toFixed(1)}%`
                  : formatPercentage(summary?.mapping_coverage_ratio ?? 0)}
              </div>
            </div>
            <div className="w-10 h-10 rounded-full bg-blue-50 flex items-center justify-center text-blue-600">
              <Shield className="w-5 h-5" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Main Content & Controls */}
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-4 border-b border-[var(--mp-border-color-default)]">
          <div>
            <CardTitle className="text-lg font-bold flex items-center gap-2">
              <Zap className="w-5 h-5 text-[var(--mp-color-brand-primary)]" />
              <span>Candidate Attack Transitions</span>
              <Badge variant="neutral" className="ml-2">
                {filteredEvents.length} of {events.length}
              </Badge>
            </CardTitle>
            <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-1">
              Evidence-backed transitions ranked by directional ball velocity, sustained control changes, and attacking-third entries.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
              onClick={fetchEvents}
            >
              Refresh
            </Button>
          </div>
        </CardHeader>

        <CardContent className="p-4 space-y-4">
          {/* Filter Bar */}
          <div className="flex flex-wrap items-center gap-3 bg-[var(--mp-color-neutral-gray50)] p-3 rounded-lg border border-[var(--mp-border-color-default)]">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--mp-color-neutral-gray700)]">
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>Filters:</span>
            </div>

            {/* Event Type Filter */}
            <div className="flex items-center gap-1">
              <label htmlFor="filter-type" className="text-xs text-[var(--mp-color-neutral-gray500)]">
                Type:
              </label>
              <select
                id="filter-type"
                aria-label="Filter by Event Type"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                className="text-xs rounded border border-[var(--mp-border-color-default)] bg-white px-2 py-1 focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
              >
                <option value="all">All Types</option>
                <option value="combined_attack_transition">Combined Transition</option>
                <option value="candidate_control_change">Control Change</option>
                <option value="rapid_forward_progression">Forward Progression</option>
                <option value="attacking_third_entry">Attacking-Third Entry</option>
              </select>
            </div>

            {/* Team Filter */}
            <div className="flex items-center gap-1">
              <label htmlFor="filter-team" className="text-xs text-[var(--mp-color-neutral-gray500)]">
                Team:
              </label>
              <select
                id="filter-team"
                aria-label="Filter by Team"
                value={teamFilter}
                onChange={(e) => setTeamFilter(e.target.value)}
                className="text-xs rounded border border-[var(--mp-border-color-default)] bg-white px-2 py-1 focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
              >
                <option value="all">All Teams</option>
                <option value="team_a">Team A</option>
                <option value="team_b">Team B</option>
                <option value="unknown">Unknown</option>
              </select>
            </div>

            {/* Confidence Filter */}
            <div className="flex items-center gap-1">
              <label htmlFor="filter-confidence" className="text-xs text-[var(--mp-color-neutral-gray500)]">
                Confidence:
              </label>
              <select
                id="filter-confidence"
                aria-label="Filter by Confidence"
                value={confidenceFilter}
                onChange={(e) => setConfidenceFilter(e.target.value)}
                className="text-xs rounded border border-[var(--mp-border-color-default)] bg-white px-2 py-1 focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
              >
                <option value="all">All Confidence</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
            </div>

            {/* Sort Order */}
            <div className="flex items-center gap-1 ml-auto">
              <label htmlFor="filter-sort" className="text-xs text-[var(--mp-color-neutral-gray500)]">
                Sort:
              </label>
              <select
                id="filter-sort"
                aria-label="Sort Transitions"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as any)}
                className="text-xs rounded border border-[var(--mp-border-color-default)] bg-white px-2 py-1 focus:outline-none focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
              >
                <option value="time_asc">Timestamp (Earliest)</option>
                <option value="time_desc">Timestamp (Latest)</option>
                <option value="confidence_desc">Confidence (Highest)</option>
              </select>
            </div>
          </div>

          {/* Replay Batch Generation Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3 p-3 bg-white rounded-lg border border-[var(--mp-border-color-default)] shadow-xs">
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={selectedEventIds.size === filteredEvents.length && filteredEvents.length > 0 ? clearSelection : selectAllFiltered}
                  className="text-xs h-7 px-2"
                >
                  {selectedEventIds.size === filteredEvents.length && filteredEvents.length > 0 ? (
                    <>
                      <CheckSquare className="w-3.5 h-3.5 mr-1 text-[var(--mp-color-brand-primary)]" />
                      Deselect All
                    </>
                  ) : (
                    <>
                      <Square className="w-3.5 h-3.5 mr-1" />
                      Select All ({filteredEvents.length})
                    </>
                  )}
                </Button>
                {selectedEventIds.size > 0 && (
                  <span className="text-xs font-semibold text-[var(--mp-color-brand-primary)]">
                    {selectedEventIds.size} selected
                  </span>
                )}
              </div>

              <div className="h-4 w-px bg-[var(--mp-border-color-default)] hidden sm:block" />

              {/* Pre-roll & Post-roll Inputs */}
              <div className="flex items-center gap-2 text-xs text-[var(--mp-color-neutral-gray600)]">
                <label className="flex items-center gap-1">
                  <span>Pre-roll:</span>
                  <input
                    type="number"
                    min="0"
                    max="15"
                    step="0.5"
                    value={preRollSeconds}
                    onChange={(e) => setPreRollSeconds(Math.max(0, parseFloat(e.target.value) || 0))}
                    className="w-14 px-1.5 py-0.5 border border-[var(--mp-border-color-default)] rounded text-right font-mono text-xs focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                  />
                  <span>s</span>
                </label>
                <label className="flex items-center gap-1 ml-1">
                  <span>Post-roll:</span>
                  <input
                    type="number"
                    min="0"
                    max="15"
                    step="0.5"
                    value={postRollSeconds}
                    onChange={(e) => setPostRollSeconds(Math.max(0, parseFloat(e.target.value) || 0))}
                    className="w-14 px-1.5 py-0.5 border border-[var(--mp-border-color-default)] rounded text-right font-mono text-xs focus:ring-1 focus:ring-[var(--mp-color-brand-primary)]"
                  />
                  <span>s</span>
                </label>
              </div>

              {/* Tactical Radar Toggle */}
              <label className="flex items-center gap-1.5 text-xs text-[var(--mp-color-neutral-gray700)] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={includeRadar}
                  onChange={(e) => setIncludeRadar(e.target.checked)}
                  className="rounded border-[var(--mp-border-color-default)] text-[var(--mp-color-brand-primary)] focus:ring-[var(--mp-color-brand-primary)]"
                />
                <span className="font-medium">Tactical Radar Overlay</span>
              </label>
            </div>

            <Button
              size="sm"
              variant="primary"
              disabled={selectedEventIds.size === 0 || isGenerating}
              onClick={() => handleGenerate()}
              leftIcon={<Film className="w-3.5 h-3.5" />}
              className="text-xs h-8"
            >
              {isGenerating
                ? 'Exporting Replays...'
                : `Export Replays (${selectedEventIds.size})`}
            </Button>
          </div>

          {generationError && (
            <div className="p-3 bg-red-50 border border-red-200 rounded-md text-xs text-red-700 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 flex-shrink-0" />
              <span>{generationError}</span>
            </div>
          )}

          {/* Events List or Empty State */}
          {filteredEvents.length === 0 ? (
            <div className="py-12">
              <EmptyState
                icon={<Zap className="w-8 h-8 text-[var(--mp-color-neutral-gray400)]" />}
                title="No Candidate Transitions Found"
                description={
                  events.length > 0
                    ? 'No candidate transitions match the selected filters. Try broadening the filter criteria.'
                    : 'No candidate transitions met the evidence thresholds in this video sequence.'
                }
              />
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Event Cards / Table */}
              <div className="lg:col-span-2 space-y-3">
                {filteredEvents.map((ev) => {
                  const isSelected = ev.event_id === selectedEventId
                  const isChecked = selectedEventIds.has(ev.event_id)
                  return (
                    <div
                      key={ev.event_id}
                      onClick={() => setSelectedEventId(ev.event_id)}
                      className={`p-4 rounded-lg border transition-all cursor-pointer ${
                        isSelected
                          ? 'border-[var(--mp-color-brand-primary)] bg-[var(--mp-color-brand-primary-light)]/20 shadow-sm'
                          : 'border-[var(--mp-border-color-default)] bg-white hover:border-[var(--mp-color-neutral-gray400)]'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-start gap-3">
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onChange={(e) => {
                              e.stopPropagation()
                              toggleSelectEvent(ev.event_id)
                            }}
                            onClick={(e) => e.stopPropagation()}
                            aria-label={`Select event ${ev.event_id}`}
                            className="mt-1 rounded border-[var(--mp-border-color-default)] text-[var(--mp-color-brand-primary)] focus:ring-[var(--mp-color-brand-primary)] cursor-pointer"
                          />
                          <div className="space-y-1">
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-xs font-semibold text-[var(--mp-color-neutral-gray500)]">
                                {ev.event_id}
                              </span>
                              <Badge variant={getTypeBadgeVariant(ev.event_type)}>
                                {getTypeLabel(ev.event_type)}
                              </Badge>
                              <Badge
                                variant={
                                  ev.team === 'team_a'
                                    ? 'info'
                                    : ev.team === 'team_b'
                                    ? 'error'
                                    : 'neutral'
                                }
                              >
                                {ev.team === 'team_a'
                                  ? 'Team A'
                                  : ev.team === 'team_b'
                                  ? 'Team B'
                                  : 'Unknown Team'}
                              </Badge>
                            </div>

                            <div className="text-xs text-[var(--mp-color-neutral-gray600)] flex items-center gap-4 mt-2">
                              <span className="flex items-center gap-1 font-mono">
                                <Clock className="w-3.5 h-3.5 text-[var(--mp-color-neutral-gray400)]" />
                                {formatNumber(getStartSec(ev), 1)}s – {formatNumber(getEndSec(ev), 1)}s ({formatNumber(ev.duration_seconds, 1)}s)
                              </span>

                              {ev.forward_progression_meters !== null &&
                                ev.forward_progression_meters !== undefined && (
                                  <span className="font-semibold text-emerald-700">
                                    +{formatNumber(ev.forward_progression_meters, 1)}m progression
                                  </span>
                                )}
                            </div>
                          </div>
                        </div>

                        <div className="flex flex-col items-end gap-1.5">
                          <div className="flex items-center gap-1.5">
                            <Badge variant={getConfidenceBadgeVariant(ev.confidence_level)}>
                              {ev.confidence_level.toUpperCase()} ({Math.round(ev.confidence_score * 100)}%)
                            </Badge>
                            <Button
                              variant="outline"
                              size="sm"
                              className="h-6 px-1.5 text-[11px]"
                              onClick={(e) => {
                                e.stopPropagation()
                                handleGenerate([ev.event_id])
                              }}
                              title="Export Replay Clip"
                            >
                              <Film className="w-3 h-3 mr-1" />
                              Replay
                            </Button>
                            <ChevronRight
                              className={`w-4 h-4 transition-transform ${
                                isSelected ? 'text-[var(--mp-color-brand-primary)] rotate-90' : 'text-[var(--mp-color-neutral-gray400)]'
                              }`}
                            />
                          </div>
                          <span className="text-[10px] text-[var(--mp-color-neutral-gray400)] uppercase tracking-wider font-mono">
                            Mapping: {ev.mapping_quality}
                          </span>
                        </div>
                      </div>

                      {ev.evidence.warnings && ev.evidence.warnings.length > 0 && (
                        <div className="mt-2.5 pt-2 border-t border-[var(--mp-border-color-default)]/60 flex items-center gap-1.5 text-xs text-amber-700">
                          <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" />
                          <span className="truncate">{ev.evidence.warnings[0]}</span>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>

              {/* Selected Event Evidence Drawer / Detail Panel */}
              <div className="lg:col-span-1">
                {selectedEvent ? (
                  <div className="bg-[var(--mp-color-neutral-gray50)] rounded-lg border border-[var(--mp-border-color-default)] p-4 space-y-4 sticky top-4">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-bold text-[var(--mp-color-neutral-gray600)]">
                            {selectedEvent.event_id}
                          </span>
                          <Badge variant={getTypeBadgeVariant(selectedEvent.event_type)}>
                            {getTypeLabel(selectedEvent.event_type)}
                          </Badge>
                        </div>
                        <h4 className="font-bold text-sm text-[var(--mp-color-neutral-gray900)] mt-1">
                          Evidence Breakdown
                        </h4>
                      </div>
                      <button
                        onClick={() => setSelectedEventId(null)}
                        className="text-[var(--mp-color-neutral-gray400)] hover:text-[var(--mp-color-neutral-gray700)]"
                        title="Close details"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>

                    {/* Quick Metrics */}
                    <div className="grid grid-cols-2 gap-2 text-xs">
                      <div className="bg-white p-2.5 rounded border border-[var(--mp-border-color-default)]">
                        <div className="text-[10px] text-[var(--mp-color-neutral-gray500)] uppercase font-semibold">
                          Time Interval
                        </div>
                        <div className="font-mono font-medium text-[var(--mp-color-neutral-gray900)] mt-0.5">
                          {formatNumber(getStartSec(selectedEvent), 2)}s – {formatNumber(getEndSec(selectedEvent), 2)}s
                        </div>
                        <div className="text-[10px] text-[var(--mp-color-neutral-gray400)] mt-0.5">
                          Frames {selectedEvent.start_frame} → {selectedEvent.end_frame}
                        </div>
                      </div>

                      <div className="bg-white p-2.5 rounded border border-[var(--mp-border-color-default)]">
                        <div className="text-[10px] text-[var(--mp-color-neutral-gray500)] uppercase font-semibold">
                          Confidence
                        </div>
                        <div className="font-semibold text-[var(--mp-color-neutral-gray900)] mt-0.5">
                          {Math.round(selectedEvent.confidence_score * 100)}% ({selectedEvent.confidence_level})
                        </div>
                        <div className="text-[10px] text-[var(--mp-color-neutral-gray400)] mt-0.5">
                          Mapping: {selectedEvent.mapping_quality}
                        </div>
                      </div>
                    </div>

                    {/* Replay Generation Action in Drawer */}
                    <div className="bg-white p-3 rounded border border-[var(--mp-border-color-default)] space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-[var(--mp-color-neutral-gray800)]">Replay Export</span>
                        <span className="text-[10px] text-[var(--mp-color-neutral-gray500)]">
                          {preRollSeconds}s pre / {postRollSeconds}s post
                        </span>
                      </div>
                      <Button
                        size="sm"
                        variant="primary"
                        className="w-full text-xs h-8"
                        disabled={isGenerating}
                        leftIcon={<Film className="w-3.5 h-3.5" />}
                        onClick={() => handleGenerate([selectedEvent.event_id])}
                      >
                        {isGenerating ? 'Exporting...' : 'Generate Replay for this Event'}
                      </Button>
                    </div>

                    {/* Progression Info */}
                    {selectedEvent.forward_progression_meters !== null &&
                      selectedEvent.forward_progression_meters !== undefined && (
                        <div className="bg-white p-3 rounded border border-[var(--mp-border-color-default)] text-xs space-y-1.5">
                          <div className="text-[10px] text-[var(--mp-color-neutral-gray500)] uppercase font-semibold">
                            Forward Progression
                          </div>
                          <div className="flex items-center justify-between">
                            <span className="text-[var(--mp-color-neutral-gray600)]">Displacement:</span>
                            <span className="font-bold text-emerald-700">
                              +{formatNumber(selectedEvent.forward_progression_meters, 2)} meters
                            </span>
                          </div>
                          {selectedEvent.evidence.average_progression_speed_mps !== null &&
                            selectedEvent.evidence.average_progression_speed_mps !== undefined && (
                              <div className="flex items-center justify-between">
                                <span className="text-[var(--mp-color-neutral-gray600)]">Avg Speed:</span>
                                <span className="font-mono text-[var(--mp-color-neutral-gray900)]">
                                  {formatNumber(selectedEvent.evidence.average_progression_speed_mps, 1)} m/s (
                                  {formatNumber(selectedEvent.evidence.average_progression_speed_mps * 3.6, 1)} km/h)
                                </span>
                              </div>
                            )}
                          {selectedEvent.evidence.start_pitch_x !== null &&
                            selectedEvent.evidence.end_pitch_x !== null && (
                              <div className="flex items-center justify-between text-[11px] text-[var(--mp-color-neutral-gray500)]">
                                <span>Pitch X Coord:</span>
                                <span className="font-mono">
                                  {formatNumber(selectedEvent.evidence.start_pitch_x ?? 0, 1)}m → {formatNumber(selectedEvent.evidence.end_pitch_x ?? 0, 1)}m
                                </span>
                              </div>
                            )}
                        </div>
                      )}

                    {/* Control Context */}
                    {(selectedEvent.control_before || selectedEvent.control_after) && (
                      <div className="bg-white p-3 rounded border border-[var(--mp-border-color-default)] text-xs space-y-2">
                        <div className="text-[10px] text-[var(--mp-color-neutral-gray500)] uppercase font-semibold">
                          Team Control Shift
                        </div>
                        <div className="flex items-center justify-between font-medium">
                          <Badge variant={selectedEvent.control_before === 'team_a' ? 'info' : 'error'}>
                            {selectedEvent.control_before === 'team_a' ? 'Team A' : 'Team B'}
                          </Badge>
                          <ArrowRight className="w-4 h-4 text-[var(--mp-color-neutral-gray400)]" />
                          <Badge variant={selectedEvent.control_after === 'team_a' ? 'info' : 'error'}>
                            {selectedEvent.control_after === 'team_a' ? 'Team A' : 'Team B'}
                          </Badge>
                        </div>
                        {selectedEvent.evidence.preceding_control_duration_seconds && (
                          <div className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
                            Preceding control sustained for {formatNumber(selectedEvent.evidence.preceding_control_duration_seconds, 2)}s
                          </div>
                        )}
                      </div>
                    )}

                    {/* Contributing Signals */}
                    <div className="bg-white p-3 rounded border border-[var(--mp-border-color-default)] text-xs space-y-2">
                      <div className="text-[10px] text-[var(--mp-color-neutral-gray500)] uppercase font-semibold">
                        Contributing Signals
                      </div>
                      <div className="space-y-1.5">
                        {selectedEvent.evidence.contributing_signals.map((sig, idx) => (
                          <div key={idx} className="flex items-start gap-1.5 text-xs text-[var(--mp-color-neutral-gray800)]">
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0 mt-0.5" />
                            <span>{sig}</span>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Warnings & Penalties */}
                    {selectedEvent.evidence.warnings.length > 0 && (
                      <div className="bg-amber-50 p-3 rounded border border-amber-200 text-xs space-y-1.5">
                        <div className="text-[10px] text-amber-800 uppercase font-semibold flex items-center gap-1">
                          <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                          <span>Uncertainties & Warnings</span>
                        </div>
                        <ul className="list-disc list-inside space-y-1 text-amber-900 text-[11px]">
                          {selectedEvent.evidence.warnings.map((warn, idx) => (
                            <li key={idx}>{warn}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Detection Method */}
                    <div className="text-[11px] text-[var(--mp-color-neutral-gray500)] space-y-0.5">
                      <div>Method: <span className="font-mono text-[var(--mp-color-neutral-gray700)]">{selectedEvent.detection_method}</span></div>
                      {selectedEvent.detection_notes && (
                        <div>{selectedEvent.detection_notes}</div>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="border border-dashed border-[var(--mp-border-color-default)] rounded-lg p-8 text-center text-xs text-[var(--mp-color-neutral-gray400)] space-y-2">
                    <Zap className="w-6 h-6 mx-auto text-[var(--mp-color-neutral-gray300)]" />
                    <div>Select an event to inspect its supporting signals, tracking evidence, and uncertainty warnings.</div>
                  </div>
                )}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Replays Gallery Section */}
      <ReplaysGallery
        jobId={jobId}
        replays={replays}
        onDeleteReplay={handleDeleteReplay}
        onRetryReplay={handleRetryReplay}
      />
    </div>
  )
}
