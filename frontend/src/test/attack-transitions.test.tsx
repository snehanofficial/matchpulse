import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { AttackTransitionsSection } from '../features/events/AttackTransitionsSection'
import { api } from '../lib/api-client'
import type { AttackTransitionEvent, EventDetectionSummary } from '../types'

vi.mock('../lib/api-client', () => ({
  api: {
    getEvents: vi.fn(),
    getEventsSummary: vi.fn(),
  },
}))

describe('AttackTransitionsSection Component', () => {
  const mockSummary: EventDetectionSummary = {
    job_id: 'test-job-4',
    total_candidate_events: 2,
    events_by_type: {
      combined_attack_transition: 1,
      candidate_control_change: 1,
    },
    events_by_team: {
      team_a: 1,
      team_b: 1,
    },
    confidence_distribution: {
      high: 1,
      medium: 1,
    },
    usable_ball_frame_ratio: 0.82,
    mapping_coverage_ratio: 0.95,
    average_event_duration_seconds: 2.1,
    notes: '2 candidate events detected',
  }

  const mockEvents: AttackTransitionEvent[] = [
    {
      event_id: 'event-001',
      event_type: 'combined_attack_transition',
      start_timestamp: 10.0,
      peak_timestamp: 11.2,
      end_timestamp: 12.5,
      start_frame: 250,
      peak_frame: 280,
      end_frame: 312,
      duration_seconds: 2.5,
      team: 'team_a',
      confidence_score: 0.88,
      confidence_level: 'high',
      mapping_quality: 'reliable',
      control_before: 'team_b',
      control_after: 'team_a',
      forward_progression_meters: 22.4,
      evidence: {
        ball_detected_count: 55,
        ball_mapped_count: 52,
        valid_ball_ratio: 0.88,
        preceding_control_duration_seconds: 1.2,
        succeeding_control_duration_seconds: 1.3,
        preceding_team: 'team_b',
        succeeding_team: 'team_a',
        start_pitch_x: 45.0,
        end_pitch_x: 67.4,
        forward_progression_meters: 22.4,
        average_progression_speed_mps: 8.96,
        max_observed_speed_mps: 11.2,
        mapping_coverage_ratio: 0.95,
        contributing_signals: [
          'Sustained team control change (team_b -> team_a)',
          'Rapid forward progression (+22.4m in 2.5s)',
        ],
        warnings: [],
      },
      detection_method: 'combined_transition_synthesis',
      detection_notes: 'Control change followed immediately by rapid progression.',
    },
    {
      event_id: 'event-002',
      event_type: 'candidate_control_change',
      start_timestamp: 15.0,
      peak_timestamp: 16.0,
      end_timestamp: 17.0,
      start_frame: 375,
      peak_frame: 400,
      end_frame: 425,
      duration_seconds: 2.0,
      team: 'team_b',
      confidence_score: 0.65,
      confidence_level: 'medium',
      mapping_quality: 'reliable',
      control_before: 'team_a',
      control_after: 'team_b',
      forward_progression_meters: null,
      evidence: {
        ball_detected_count: 40,
        ball_mapped_count: 38,
        valid_ball_ratio: 0.80,
        preceding_control_duration_seconds: 0.9,
        succeeding_control_duration_seconds: 1.1,
        preceding_team: 'team_a',
        succeeding_team: 'team_b',
        start_pitch_x: null,
        end_pitch_x: null,
        forward_progression_meters: null,
        average_progression_speed_mps: null,
        max_observed_speed_mps: null,
        mapping_coverage_ratio: 0.92,
        contributing_signals: ['Sustained team control change (team_a -> team_b)'],
        warnings: ['Ball missing in 20% of frames'],
      },
      detection_method: 'sustained_control_shift',
      detection_notes: 'Heuristic proximity shift.',
    },
  ]

  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.getEventsSummary).mockResolvedValue(mockSummary)
  })

  it('renders loading state initially', () => {
    vi.mocked(api.getEvents).mockReturnValue(new Promise(() => {}))
    render(<AttackTransitionsSection jobId="test-job-4" />)
    expect(screen.getByText(/Analyzing Attack Transitions/i)).toBeTruthy()
  })

  it('renders error state when API fails', async () => {
    vi.mocked(api.getEvents).mockRejectedValue(new Error('Network error loading events'))
    render(<AttackTransitionsSection jobId="test-job-4" />)

    await waitFor(() => {
      expect(screen.getByText(/Failed to Load Attack Transitions/i)).toBeTruthy()
    })
    expect(screen.getByText(/Network error loading events/i)).toBeTruthy()
  })

  it('renders summary metrics and event cards', async () => {
    vi.mocked(api.getEvents).mockResolvedValue(mockEvents)
    vi.mocked(api.getEventsSummary).mockResolvedValue(mockSummary)

    render(<AttackTransitionsSection jobId="test-job-4" eventsSummary={mockSummary} />)

    await waitFor(() => {
      expect(screen.getByText('event-001')).toBeTruthy()
    })

    // Metric cards
    expect(screen.getByText('Candidate Transitions')).toBeTruthy()
    expect(screen.getByText('Combined Transitions')).toBeTruthy()
    expect(screen.getByText('event-002')).toBeTruthy()
    expect(screen.getAllByText(/Combined Transition/i).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Control Change/i).length).toBeGreaterThan(0)
  })

  it('filters events by type', async () => {
    vi.mocked(api.getEvents).mockResolvedValue(mockEvents)
    vi.mocked(api.getEventsSummary).mockResolvedValue(mockSummary)

    render(<AttackTransitionsSection jobId="test-job-4" eventsSummary={mockSummary} />)

    await waitFor(() => {
      expect(screen.getByText('event-001')).toBeTruthy()
    })

    const typeSelect = screen.getByLabelText(/Filter by Event Type/i)
    fireEvent.change(typeSelect, { target: { value: 'candidate_control_change' } })

    // event-001 should be hidden, event-002 should be visible
    expect(screen.queryByText('event-001')).toBeNull()
    expect(screen.getByText('event-002')).toBeTruthy()
  })

  it('filters events by team', async () => {
    vi.mocked(api.getEvents).mockResolvedValue(mockEvents)
    vi.mocked(api.getEventsSummary).mockResolvedValue(mockSummary)

    render(<AttackTransitionsSection jobId="test-job-4" eventsSummary={mockSummary} />)

    await waitFor(() => {
      expect(screen.getByText('event-001')).toBeTruthy()
    })

    const teamSelect = screen.getByLabelText(/Filter by Team/i)
    fireEvent.change(teamSelect, { target: { value: 'team_a' } })

    expect(screen.getByText('event-001')).toBeTruthy()
    expect(screen.queryByText('event-002')).toBeNull()
  })

  it('filters events by confidence', async () => {
    vi.mocked(api.getEvents).mockResolvedValue(mockEvents)
    vi.mocked(api.getEventsSummary).mockResolvedValue(mockSummary)

    render(<AttackTransitionsSection jobId="test-job-4" eventsSummary={mockSummary} />)

    await waitFor(() => {
      expect(screen.getByText('event-001')).toBeTruthy()
    })

    const confidenceSelect = screen.getByLabelText(/Filter by Confidence/i)
    fireEvent.change(confidenceSelect, { target: { value: 'medium' } })

    expect(screen.queryByText('event-001')).toBeNull()
    expect(screen.getByText('event-002')).toBeTruthy()
  })

  it('selects an event and displays evidence details', async () => {
    vi.mocked(api.getEvents).mockResolvedValue(mockEvents)
    vi.mocked(api.getEventsSummary).mockResolvedValue(mockSummary)

    render(<AttackTransitionsSection jobId="test-job-4" eventsSummary={mockSummary} />)

    await waitFor(() => {
      expect(screen.getByText('event-001')).toBeTruthy()
    })

    // Click on event-001
    fireEvent.click(screen.getByText('event-001'))

    // Check detail panel opens
    expect(screen.getByText('Evidence Breakdown')).toBeTruthy()
    expect(screen.getByText(/Displacement:/i)).toBeTruthy()
    expect(screen.getByText(/\+22\.40? meters/i)).toBeTruthy()
    expect(screen.getByText(/Sustained team control change/i)).toBeTruthy()
    expect(screen.getByText('combined_transition_synthesis')).toBeTruthy()
  })

  it('shows empty state when no transitions are found', async () => {
    vi.mocked(api.getEvents).mockResolvedValue([])
    vi.mocked(api.getEventsSummary).mockResolvedValue({
      ...mockSummary,
      total_candidate_events: 0,
      events_by_type: {},
    })

    render(<AttackTransitionsSection jobId="test-job-4" />)

    await waitFor(() => {
      expect(screen.getByText(/No Candidate Transitions Found/i)).toBeTruthy()
    })
  })
})
