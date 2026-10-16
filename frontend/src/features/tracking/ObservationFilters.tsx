import { RotateCcw, Search } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import type { ObjectClass, TeamLabel, MappingStatus } from '../../types'

export interface FilterState {
  objectClass: ObjectClass | 'all'
  team: TeamLabel | 'all'
  mappingStatus: MappingStatus | 'all'
  trackId: string
  frameIndex: string
}

interface ObservationFiltersProps {
  filters: FilterState
  onChange: (filters: FilterState) => void
  onReset: () => void
  totalCount: number
  filteredCount: number
}

export function ObservationFilters({
  filters,
  onChange,
  onReset,
  totalCount,
  filteredCount,
}: ObservationFiltersProps) {
  const isFiltered =
    filters.objectClass !== 'all' ||
    filters.team !== 'all' ||
    filters.mappingStatus !== 'all' ||
    filters.trackId !== '' ||
    filters.frameIndex !== ''

  return (
    <div className="bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-[var(--mp-color-neutral-gray900)] uppercase tracking-wider">
            Filter Observations
          </span>
          <span className="text-xs text-[var(--mp-color-neutral-gray500)]">
            Showing {filteredCount.toLocaleString()} of {totalCount.toLocaleString()} records
          </span>
        </div>

        {isFiltered && (
          <Button
            size="sm"
            variant="ghost"
            leftIcon={<RotateCcw className="w-3.5 h-3.5" />}
            onClick={onReset}
          >
            Reset Filters
          </Button>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {/* Object Class */}
        <div>
          <label
            htmlFor="filter-object-type"
            className="block text-xs font-medium text-[var(--mp-color-neutral-gray700)] mb-1"
          >
            Object Type
          </label>
          <select
            id="filter-object-type"
            value={filters.objectClass}
            onChange={(e) =>
              onChange({ ...filters, objectClass: e.target.value as ObjectClass | 'all' })
            }
            className="w-full text-xs h-9 px-2.5 rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] bg-white text-[var(--mp-color-neutral-gray800)] focus:ring-2 focus:ring-[var(--mp-color-brand-primary)] focus:outline-none"
          >
            <option value="all">All Objects</option>
            <option value="player">Player</option>
            <option value="ball">Ball</option>
            <option value="goalkeeper">Goalkeeper</option>
            <option value="referee">Referee</option>
          </select>
        </div>

        {/* Team */}
        <div>
          <label
            htmlFor="filter-team"
            className="block text-xs font-medium text-[var(--mp-color-neutral-gray700)] mb-1"
          >
            Team
          </label>
          <select
            id="filter-team"
            value={filters.team}
            onChange={(e) =>
              onChange({ ...filters, team: e.target.value as TeamLabel | 'all' })
            }
            className="w-full text-xs h-9 px-2.5 rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] bg-white text-[var(--mp-color-neutral-gray800)] focus:ring-2 focus:ring-[var(--mp-color-brand-primary)] focus:outline-none"
          >
            <option value="all">All Teams</option>
            <option value="team_a">Team A (Blue)</option>
            <option value="team_b">Team B (Red)</option>
            <option value="unknown">Unknown</option>
          </select>
        </div>

        {/* Mapping Status */}
        <div>
          <label
            htmlFor="filter-mapping-status"
            className="block text-xs font-medium text-[var(--mp-color-neutral-gray700)] mb-1"
          >
            Pitch Mapping
          </label>
          <select
            id="filter-mapping-status"
            value={filters.mappingStatus}
            onChange={(e) =>
              onChange({
                ...filters,
                mappingStatus: e.target.value as MappingStatus | 'all',
              })
            }
            className="w-full text-xs h-9 px-2.5 rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] bg-white text-[var(--mp-color-neutral-gray800)] focus:ring-2 focus:ring-[var(--mp-color-brand-primary)] focus:outline-none"
          >
            <option value="all">All Statuses</option>
            <option value="mapped">Mapped</option>
            <option value="unmapped">Unmapped</option>
            <option value="out_of_bounds">Out of Bounds</option>
          </select>
        </div>

        {/* Track ID */}
        <div>
          <label
            htmlFor="filter-track-id"
            className="block text-xs font-medium text-[var(--mp-color-neutral-gray700)] mb-1"
          >
            Track ID
          </label>
          <div className="relative">
            <input
              id="filter-track-id"
              type="text"
              placeholder="e.g. 1"
              value={filters.trackId}
              onChange={(e) => onChange({ ...filters, trackId: e.target.value.trim() })}
              className="w-full text-xs h-9 pl-8 pr-2.5 rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] bg-white text-[var(--mp-color-neutral-gray800)] focus:ring-2 focus:ring-[var(--mp-color-brand-primary)] focus:outline-none"
            />
            <Search className="w-3.5 h-3.5 text-[var(--mp-color-neutral-gray400)] absolute left-2.5 top-2.5 pointer-events-none" />
          </div>
        </div>

        {/* Frame Number */}
        <div>
          <label
            htmlFor="filter-frame-index"
            className="block text-xs font-medium text-[var(--mp-color-neutral-gray700)] mb-1"
          >
            Frame Index
          </label>
          <input
            id="filter-frame-index"
            type="number"
            placeholder="e.g. 100"
            value={filters.frameIndex}
            onChange={(e) => onChange({ ...filters, frameIndex: e.target.value.trim() })}
            className="w-full text-xs h-9 px-2.5 rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] bg-white text-[var(--mp-color-neutral-gray800)] focus:ring-2 focus:ring-[var(--mp-color-brand-primary)] focus:outline-none"
          />
        </div>
      </div>
    </div>
  )
}
