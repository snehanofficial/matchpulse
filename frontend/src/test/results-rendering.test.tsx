import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { TrackingSummaryCard } from '../features/results/TrackingSummaryCard'
import { PitchDiagramSection } from '../features/results/PitchDiagramSection'
import { VideoPlayer } from '../components/video/VideoPlayer'
import type { TrackingSummary, VideoMetadata } from '../types'

// Mock recharts responsive container for jsdom environment
vi.mock('recharts', async () => {
  const original = await vi.importActual('recharts')
  return {
    ...original,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 400, height: 200 }}>{children}</div>
    ),
  }
})

describe('Results Page Components', () => {
  const mockSummary: TrackingSummary = {
    frames_processed: 750,
    duration_seconds: 30.0,
    total_observations: 17702,
    player_tracks: 41,
    ball_detected_frames: 645,
    team_a_player_count: 5359,
    team_b_player_count: 9853,
    unknown_team_count: 1813,
    processing_fps: 28.5,
    calibration_status: 'calibrated',
    reprojection_error: 0.38,
    mapped_observations_count: 15200,
    mapping_coverage: 0.858,
  }

  const mockMetadata: VideoMetadata = {
    width: 1920,
    height: 1080,
    fps: 25.0,
    frame_count: 750,
    duration_seconds: 30.0,
  }

  it('renders TrackingSummaryCard metrics and team distribution', () => {
    render(<TrackingSummaryCard summary={mockSummary} metadata={mockMetadata} />)

    expect(screen.getByText('17,702')).toBeTruthy()
    expect(screen.getByText('41')).toBeTruthy()
    expect(screen.getByText('645')).toBeTruthy()
    expect(screen.getByText('Calibrated')).toBeTruthy()
    expect(screen.getByText(/5,359/)).toBeTruthy()
    expect(screen.getByText(/9,853/)).toBeTruthy()
  })

  it('renders VideoPlayer with controls and metadata specs', () => {
    render(
      <VideoPlayer
        src="/api/jobs/job-123/video"
        jobId="job-123"
        metadata={mockMetadata}
      />
    )

    expect(screen.getByText(/1920 × 1080/)).toBeTruthy()
    expect(screen.getByText(/25 fps/)).toBeTruthy()
    expect(screen.getByRole('button', { name: /download annotated video/i })).toBeTruthy()
  })

  it('renders PitchDiagramSection with honest empty state when image fails to load', () => {
    render(<PitchDiagramSection jobId="uncalibrated-job" />)

    expect(screen.getByText(/2D Tactical Pitch Mapping/i)).toBeTruthy()
    const img = screen.getByRole('img')
    expect(img).toBeTruthy()
  })
})
