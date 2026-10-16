import { useState, useMemo } from 'react'
import { Download, ChevronLeft, ChevronRight, Layers } from 'lucide-react'
import type { TrackObservation } from '../../types'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { EmptyState } from '../../components/ui/EmptyState'
import { formatDuration, formatPercentage } from '../../lib/formatters'
import { ObservationFilters, type FilterState } from './ObservationFilters'

interface ObservationsTableProps {
  observations: TrackObservation[]
  jobId: string
  className?: string
}

export function ObservationsTable({
  observations,
  jobId,
  className = '',
}: ObservationsTableProps) {
  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)

  const [filters, setFilters] = useState<FilterState>({
    objectClass: 'all',
    team: 'all',
    mappingStatus: 'all',
    trackId: '',
    frameIndex: '',
  })

  const resetFilters = () => {
    setFilters({
      objectClass: 'all',
      team: 'all',
      mappingStatus: 'all',
      trackId: '',
      frameIndex: '',
    })
    setCurrentPage(1)
  }

  const handleFilterChange = (newFilters: FilterState) => {
    setFilters(newFilters)
    setCurrentPage(1)
  }

  // Filter observations
  const filtered = useMemo(() => {
    return observations.filter((obs) => {
      if (filters.objectClass !== 'all' && obs.object_class !== filters.objectClass) {
        return false
      }
      if (filters.team !== 'all' && obs.team !== filters.team) {
        return false
      }
      const mStatus = obs.mapping_status || 'unmapped'
      if (filters.mappingStatus !== 'all' && mStatus !== filters.mappingStatus) {
        return false
      }
      if (filters.trackId !== '') {
        const tId = obs.track_id !== null ? String(obs.track_id) : ''
        if (!tId.includes(filters.trackId)) return false
      }
      if (filters.frameIndex !== '') {
        if (String(obs.frame_index) !== filters.frameIndex) return false
      }
      return true
    })
  }, [observations, filters])

  // Pagination
  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const paginatedRows = useMemo(() => {
    const start = (currentPage - 1) * pageSize
    return filtered.slice(start, start + pageSize)
  }, [filtered, currentPage, pageSize])

  const handleExportJson = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(filtered, null, 2))
    const dlAnchor = document.createElement('a')
    dlAnchor.setAttribute('href', dataStr)
    dlAnchor.setAttribute('download', `matchpulse_${jobId}_observations.json`)
    document.body.appendChild(dlAnchor)
    dlAnchor.click()
    dlAnchor.remove()
  }

  return (
    <div className={`space-y-4 ${className}`}>
      {/* Filters bar */}
      <ObservationFilters
        filters={filters}
        onChange={handleFilterChange}
        onReset={resetFilters}
        totalCount={observations.length}
        filteredCount={filtered.length}
      />

      {/* Main Table Card */}
      <Card>
        <div className="p-4 border-b border-[var(--mp-border-color-default)] flex flex-wrap items-center justify-between gap-3 bg-[var(--mp-color-neutral-gray50)]">
          <div className="flex items-center gap-2">
            <Layers className="w-4 h-4 text-[var(--mp-color-neutral-gray600)]" />
            <h4 className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)]">
              Tracking Observations Log
            </h4>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 text-xs text-[var(--mp-color-neutral-gray600)]">
              <span>Per page:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value))
                  setCurrentPage(1)
                }}
                className="text-xs h-8 px-2 border border-[var(--mp-border-color-default)] rounded bg-white"
              >
                <option value={25}>25</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
            </div>

            <Button
              size="sm"
              variant="outline"
              leftIcon={<Download className="w-3.5 h-3.5" />}
              onClick={handleExportJson}
            >
              Export JSON
            </Button>
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="p-8">
            <EmptyState
              title="No observations match the selected criteria"
              description="Try adjusting or clearing your filters to see tracking data."
              action={
                <Button size="sm" variant="outline" onClick={resetFilters}>
                  Clear Filters
                </Button>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--mp-border-color-default)] bg-[var(--mp-color-neutral-gray50)] text-[var(--mp-color-neutral-gray600)] font-medium">
                  <th className="py-2.5 px-3">Frame</th>
                  <th className="py-2.5 px-3">Time</th>
                  <th className="py-2.5 px-3">Type</th>
                  <th className="py-2.5 px-3">Track ID</th>
                  <th className="py-2.5 px-3">Team</th>
                  <th className="py-2.5 px-3">Footpoint (px)</th>
                  <th className="py-2.5 px-3">Pitch Position (m)</th>
                  <th className="py-2.5 px-3">Mapping</th>
                  <th className="py-2.5 px-3 text-right">Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--mp-border-color-default)] text-[var(--mp-color-neutral-gray800)]">
                {paginatedRows.map((obs, idx) => {
                  const mStatus = obs.mapping_status || 'unmapped'
                  const pitchCoord =
                    obs.pitch_x !== null && obs.pitch_y !== null && obs.pitch_x !== undefined && obs.pitch_y !== undefined
                      ? `${obs.pitch_x.toFixed(1)}m, ${obs.pitch_y.toFixed(1)}m`
                      : '—'

                  return (
                    <tr
                      key={`${obs.frame_index}-${obs.track_id ?? 'ball'}-${idx}`}
                      className="hover:bg-[var(--mp-color-neutral-gray50)] transition-colors font-mono"
                    >
                      <td className="py-2.5 px-3 font-semibold text-[var(--mp-color-neutral-gray900)]">
                        #{obs.frame_index}
                      </td>
                      <td className="py-2.5 px-3 text-[var(--mp-color-neutral-gray600)]">
                        {formatDuration(obs.timestamp_seconds)}
                      </td>
                      <td className="py-2.5 px-3 font-sans">
                        <Badge objectClass={obs.object_class} />
                      </td>
                      <td className="py-2.5 px-3">
                        {obs.track_id !== null ? (
                          <span className="font-semibold text-[var(--mp-color-brand-primary)]">
                            #{obs.track_id}
                          </span>
                        ) : (
                          <span className="text-[var(--mp-color-neutral-gray400)]">—</span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-sans">
                        <Badge team={obs.team} />
                      </td>
                      <td className="py-2.5 px-3 text-[var(--mp-color-neutral-gray600)]">
                        ({Math.round(obs.footpoint_x)}, {Math.round(obs.footpoint_y)})
                      </td>
                      <td className="py-2.5 px-3">
                        {pitchCoord !== '—' ? (
                          <span className="text-[var(--mp-color-neutral-gray900)]">
                            {pitchCoord}
                          </span>
                        ) : (
                          <span className="text-[var(--mp-color-neutral-gray400)] font-sans">
                            Unmapped
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-sans">
                        <Badge mappingStatus={mStatus} />
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {formatPercentage(obs.confidence)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Footer */}
        {filtered.length > 0 && (
          <div className="px-4 py-3 border-t border-[var(--mp-border-color-default)] bg-[var(--mp-color-neutral-gray50)] flex items-center justify-between text-xs">
            <span className="text-[var(--mp-color-neutral-gray500)]">
              Page {currentPage} of {totalPages} ({filtered.length.toLocaleString()} items)
            </span>

            <div className="flex items-center gap-1.5">
              <Button
                size="sm"
                variant="outline"
                disabled={currentPage <= 1}
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                aria-label="Previous page"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </Button>

              <span className="px-2 font-medium text-[var(--mp-color-neutral-gray700)]">
                {currentPage} / {totalPages}
              </span>

              <Button
                size="sm"
                variant="outline"
                disabled={currentPage >= totalPages}
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                aria-label="Next page"
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
