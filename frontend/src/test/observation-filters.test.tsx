import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { ObservationsTable } from '../features/tracking/ObservationsTable'
import type { TrackObservation } from '../types'

const mockObservations: TrackObservation[] = [
  {
    frame_index: 0,
    timestamp_seconds: 0.0,
    track_id: 1,
    object_class: 'player',
    team: 'team_a',
    bbox: { x1: 100, y1: 200, x2: 120, y2: 250 },
    confidence: 0.95,
    footpoint_x: 110,
    footpoint_y: 250,
    pitch_x: 52.5,
    pitch_y: 34.0,
    mapping_status: 'mapped',
  },
  {
    frame_index: 0,
    timestamp_seconds: 0.0,
    track_id: 2,
    object_class: 'player',
    team: 'team_b',
    bbox: { x1: 300, y1: 220, x2: 320, y2: 270 },
    confidence: 0.92,
    footpoint_x: 310,
    footpoint_y: 270,
    pitch_x: 70.0,
    pitch_y: 20.0,
    mapping_status: 'mapped',
  },
  {
    frame_index: 1,
    timestamp_seconds: 0.04,
    track_id: null,
    object_class: 'ball',
    team: 'unknown',
    bbox: { x1: 500, y1: 400, x2: 515, y2: 415 },
    confidence: 0.88,
    footpoint_x: 507.5,
    footpoint_y: 407.5,
    pitch_x: null,
    pitch_y: null,
    mapping_status: 'unmapped',
  },
]

describe('ObservationsTable & Filtering', () => {
  it('renders table headers and observations rows', () => {
    render(<ObservationsTable observations={mockObservations} jobId="job-1" />)

    expect(screen.getByText('Tracking Observations Log')).toBeTruthy()
    expect(screen.getByText('Showing 3 of 3 records')).toBeTruthy()
    expect(screen.getByText('#2')).toBeTruthy()
    expect(screen.getAllByText('Ball').length).toBeGreaterThan(0)
  })

  it('filters observations by object type', () => {
    render(<ObservationsTable observations={mockObservations} jobId="job-1" />)

    const select = screen.getByLabelText(/object type/i)
    fireEvent.change(select, { target: { value: 'ball' } })

    expect(screen.getByText('Showing 1 of 3 records')).toBeTruthy()
    expect(screen.queryByText('#2')).toBeNull()
    expect(screen.getAllByText('Ball').length).toBeGreaterThan(0)
  })

  it('filters observations by team', () => {
    render(<ObservationsTable observations={mockObservations} jobId="job-1" />)

    const select = screen.getByLabelText(/team/i)
    fireEvent.change(select, { target: { value: 'team_b' } })

    expect(screen.getByText('Showing 1 of 3 records')).toBeTruthy()
    expect(screen.getByText('#2')).toBeTruthy()
  })

  it('filters observations by mapping status', () => {
    render(<ObservationsTable observations={mockObservations} jobId="job-1" />)

    const select = screen.getByLabelText(/pitch mapping/i)
    fireEvent.change(select, { target: { value: 'unmapped' } })

    expect(screen.getByText('Showing 1 of 3 records')).toBeTruthy()
    expect(screen.getAllByText('Ball').length).toBeGreaterThan(0)
    expect(screen.queryByText('#2')).toBeNull()
  })

  it('resets filters when clicking reset button', () => {
    render(<ObservationsTable observations={mockObservations} jobId="job-1" />)

    const select = screen.getByLabelText(/object type/i)
    fireEvent.change(select, { target: { value: 'ball' } })
    expect(screen.getByText('Showing 1 of 3 records')).toBeTruthy()

    const resetBtn = screen.getByRole('button', { name: /reset filters/i })
    fireEvent.click(resetBtn)

    expect(screen.getByText('Showing 3 of 3 records')).toBeTruthy()
  })
})
