import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { SpatialAnalyticsSection } from '../features/spatial/SpatialAnalyticsSection'
import type { SpatialAnalyticsResult } from '../types'

describe('SpatialAnalyticsSection Component', () => {
  const mockSpatialAnalytics: SpatialAnalyticsResult = {
    job_id: 'job-test-phase3',
    match_context: {
      team_a_name: 'Arsenal',
      team_b_name: 'Chelsea',
      team_a_direction: 'left_to_right',
      team_b_direction: 'right_to_left',
      coordinate_orientation: 'standard_pitch_105x68',
      max_plausible_speed_mps: 12.5,
      max_ball_speed_mps: 40.0,
      max_interpolation_interval_seconds: 1.0,
      min_displacement_meters: 0.2,
      pitch_length_meters: 105.0,
      pitch_width_meters: 68.0,
      defensive_third_boundary_meters: 35.0,
      attacking_third_boundary_meters: 70.0,
    },
    mapping_quality: {
      total_observations: 1000,
      mapped_observations: 850,
      unmapped_observations: 50,
      out_of_bounds_observations: 100,
      coverage_ratio: 0.85,
      discontinuities_detected: 12,
      calibration_status: 'calibrated',
      mean_reprojection_error_meters: 0.45,
    },
    team_summaries: {
      team_a: {
        team: 'team_a',
        team_name: 'Arsenal',
        attacking_direction: 'left_to_right',
        active_player_tracks: 10,
        mapped_observations_count: 450,
        mapping_coverage_ratio: 0.88,
        average_centroid_x: 48.5,
        average_centroid_y: 32.0,
        third_distribution: {
          defensive_pct: 20.0,
          middle_pct: 70.0,
          attacking_pct: 10.0,
          unknown_pct: 0.0,
        },
        total_forward_progression_meters: 35.5,
      },
      team_b: {
        team: 'team_b',
        team_name: 'Chelsea',
        attacking_direction: 'right_to_left',
        active_player_tracks: 11,
        mapped_observations_count: 400,
        mapping_coverage_ratio: 0.82,
        average_centroid_x: 58.0,
        average_centroid_y: 34.5,
        third_distribution: {
          defensive_pct: 15.0,
          middle_pct: 75.0,
          attacking_pct: 10.0,
          unknown_pct: 0.0,
        },
        total_forward_progression_meters: -12.4,
      },
    },
    player_summaries: [
      {
        track_id: 7,
        team: 'team_a',
        observations_count: 50,
        mapped_observations_count: 45,
        mapping_ratio: 0.9,
        total_distance_meters: 85.2,
        max_speed_mps: 8.5,
        max_speed_kmh: 30.6,
        average_speed_mps: 4.2,
        forward_progression_meters: 22.0,
        third_distribution: {
          defensive_pct: 10.0,
          middle_pct: 60.0,
          attacking_pct: 30.0,
          unknown_pct: 0.0,
        },
        centroid_pitch_x: 55.4,
        centroid_pitch_y: 28.1,
        discontinuities_detected: 1,
      },
      {
        track_id: 19,
        team: 'team_b',
        observations_count: 40,
        mapped_observations_count: 36,
        mapping_ratio: 0.9,
        total_distance_meters: 62.1,
        max_speed_mps: 7.1,
        max_speed_kmh: 25.6,
        average_speed_mps: 3.5,
        forward_progression_meters: -5.0,
        third_distribution: {
          defensive_pct: 20.0,
          middle_pct: 80.0,
          attacking_pct: 0.0,
          unknown_pct: 0.0,
        },
        centroid_pitch_x: 62.0,
        centroid_pitch_y: 30.0,
        discontinuities_detected: 0,
      },
    ],
    ball_summary: {
      detected_frames: 40,
      mapped_frames: 35,
      mapping_ratio: 0.875,
      total_distance_meters: 110.5,
      max_speed_mps: 22.0,
      max_speed_kmh: 79.2,
      average_speed_mps: 12.0,
      third_distribution: {
        defensive_pct: 25.0,
        middle_pct: 50.0,
        attacking_pct: 25.0,
        unknown_pct: 0.0,
      },
      is_spatially_reliable: true,
      evidence_notes: 'Ball detected in 40 frames (35 mapped). Coverage: 87.5%.',
    },
  }

  it('renders honest empty state when spatialAnalytics is missing', () => {
    render(<SpatialAnalyticsSection jobId="job-empty" spatialAnalytics={null} />)
    expect(screen.getByText(/Spatial Analytics Not Available/i)).toBeTruthy()
  })

  it('renders match context with configured team names and directions', () => {
    render(<SpatialAnalyticsSection jobId="job-test-phase3" spatialAnalytics={mockSpatialAnalytics} />)
    expect(screen.getAllByText('Arsenal').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Chelsea').length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Left to Right \(→\)/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Right to Left \(←\)/).length).toBeGreaterThan(0)
  })

  it('renders mapping quality diagnostics and coverage', () => {
    render(<SpatialAnalyticsSection jobId="job-test-phase3" spatialAnalytics={mockSpatialAnalytics} />)
    expect(screen.getByText('85.0%')).toBeTruthy()
    expect(screen.getByText('850 mapped')).toBeTruthy()
    expect(screen.getByText('12')).toBeTruthy() // Discontinuities
    expect(screen.getByText('±0.45m error')).toBeTruthy()
  })

  it('renders team tactical summaries and third breakdown', () => {
    render(<SpatialAnalyticsSection jobId="job-test-phase3" spatialAnalytics={mockSpatialAnalytics} />)
    expect(screen.getByText('+35.5 m')).toBeTruthy()
    expect(screen.getByText('-12.4 m')).toBeTruthy()
    expect(screen.getByText(/Def 20% • Mid 70% • Att 10%/)).toBeTruthy()
  })

  it('renders ball evidence note and reliability badge', () => {
    render(<SpatialAnalyticsSection jobId="job-test-phase3" spatialAnalytics={mockSpatialAnalytics} />)
    expect(screen.getByText('Spatially Reliable')).toBeTruthy()
    expect(screen.getByText(/Ball detected in 40 frames/i)).toBeTruthy()
    expect(screen.getByText('79.2 km/h')).toBeTruthy()
  })

  it('renders individual player rows and filters by team', () => {
    render(<SpatialAnalyticsSection jobId="job-test-phase3" spatialAnalytics={mockSpatialAnalytics} />)
    expect(screen.getByText('#7')).toBeTruthy()
    expect(screen.getByText('#19')).toBeTruthy()
    expect(screen.getByText('+22.0 m')).toBeTruthy()

    // Filter to Chelsea (Team B) only
    const chelseaFilterBtn = screen.getByRole('button', { name: /^Chelsea/i })
    fireEvent.click(chelseaFilterBtn)

    expect(screen.queryByText('#7')).toBeNull()
    expect(screen.getByText('#19')).toBeTruthy()
  })
})
