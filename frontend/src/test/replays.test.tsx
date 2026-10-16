import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { AttackTransitionsSection } from '../features/events/AttackTransitionsSection'
import { ReplaysGallery } from '../features/events/ReplaysGallery'
import { api } from '../lib/api-client'
import type { AttackTransitionEvent, EventDetectionSummary, ReplayMetadata } from '../types'

vi.mock('../lib/api-client', () => ({
  api: {
    getEvents: vi.fn(),
    getEventsSummary: vi.fn(),
    generateReplays: vi.fn(),
    getReplays: vi.fn(),
    getReplayDetail: vi.fn(),
    getReplayVideoUrl: vi.fn((jobId, replayId) => `/api/jobs/${jobId}/replays/${replayId}/video`),
    getReplayDownloadUrl: vi.fn((jobId, replayId) => `/api/jobs/${jobId}/replays/${replayId}/download`),
    deleteReplay: vi.fn(),
  },
}))

describe('Phase 5 Replay Generation & Export UI Tests', () => {
  const mockSummary: EventDetectionSummary = {
    job_id: 'job-phase5',
    total_candidate_events: 2,
    events_by_type: { combined_attack_transition: 2 },
    events_by_team: { team_a: 1, team_b: 1 },
    confidence_distribution: { high: 2 },
    usable_ball_frame_ratio: 0.9,
    mapping_coverage_ratio: 0.9,
    average_event_duration_seconds: 2.5,
  }

  const mockEvents: AttackTransitionEvent[] = [
    {
      event_id: 'event-001',
      event_type: 'combined_attack_transition',
      start_timestamp: 10.0,
      peak_timestamp: 11.5,
      end_timestamp: 13.0,
      start_frame: 250,
      peak_frame: 287,
      end_frame: 325,
      duration_seconds: 3.0,
      team: 'team_a',
      confidence_score: 0.92,
      confidence_level: 'high',
      mapping_quality: 'reliable',
      control_before: 'team_b',
      control_after: 'team_a',
      forward_progression_meters: 25.5,
      evidence: {
        ball_detected_count: 60,
        ball_mapped_count: 58,
        valid_ball_ratio: 0.95,
        preceding_control_duration_seconds: 1.5,
        succeeding_control_duration_seconds: 1.5,
        preceding_team: 'team_b',
        succeeding_team: 'team_a',
        start_pitch_x: 40.0,
        end_pitch_x: 65.5,
        forward_progression_meters: 25.5,
        average_progression_speed_mps: 8.5,
        max_observed_speed_mps: 11.0,
        mapping_coverage_ratio: 0.95,
        contributing_signals: ['Turnover control change', 'Forward progression'],
        warnings: [],
      },
      detection_method: 'combined_transition_synthesis',
    },
    {
      event_id: 'event-002',
      event_type: 'combined_attack_transition',
      start_timestamp: 20.0,
      peak_timestamp: 21.0,
      end_timestamp: 22.0,
      start_frame: 500,
      peak_frame: 525,
      end_frame: 550,
      duration_seconds: 2.0,
      team: 'team_b',
      confidence_score: 0.85,
      confidence_level: 'high',
      mapping_quality: 'reliable',
      control_before: 'team_a',
      control_after: 'team_b',
      forward_progression_meters: 18.0,
      evidence: {
        ball_detected_count: 45,
        ball_mapped_count: 42,
        valid_ball_ratio: 0.9,
        preceding_control_duration_seconds: 1.0,
        succeeding_control_duration_seconds: 1.0,
        preceding_team: 'team_a',
        succeeding_team: 'team_b',
        start_pitch_x: 50.0,
        end_pitch_x: 68.0,
        forward_progression_meters: 18.0,
        average_progression_speed_mps: 9.0,
        max_observed_speed_mps: 10.5,
        mapping_coverage_ratio: 0.9,
        contributing_signals: ['Turnover control change'],
        warnings: [],
      },
      detection_method: 'combined_transition_synthesis',
    },
  ]

  const mockReplays: ReplayMetadata[] = [
    {
      replay_id: 'rep-completed',
      job_id: 'job-phase5',
      event_id: 'event-001',
      event_type: 'combined_attack_transition',
      team: 'team_a',
      team_name: 'Team A',
      confidence_score: 0.92,
      confidence_level: 'high',
      event_start_seconds: 10.0,
      event_peak_seconds: 11.5,
      event_end_seconds: 13.0,
      requested_start_seconds: 7.0,
      requested_end_seconds: 17.0,
      actual_start_seconds: 7.0,
      actual_end_seconds: 17.0,
      pre_roll_seconds: 3.0,
      post_roll_seconds: 4.0,
      source_duration_seconds: 60.0,
      clip_duration_seconds: 10.0,
      video_width: 1280,
      video_height: 720,
      fps: 25.0,
      file_size_bytes: 4500000,
      has_radar_overlay: true,
      radar_status: 'rendered',
      radar_notes: null,
      status: 'completed',
      error_message: null,
      video_url: '/api/jobs/job-phase5/replays/rep-completed/video',
      download_url: '/api/jobs/job-phase5/replays/rep-completed/download',
      created_at: '2026-10-16T12:00:00Z',
    },
    {
      replay_id: 'rep-unavail',
      job_id: 'job-phase5',
      event_id: 'event-002',
      event_type: 'combined_attack_transition',
      team: 'team_b',
      team_name: 'Team B',
      confidence_score: 0.85,
      confidence_level: 'high',
      event_start_seconds: 20.0,
      event_peak_seconds: 21.0,
      event_end_seconds: 22.0,
      requested_start_seconds: 17.0,
      requested_end_seconds: 26.0,
      actual_start_seconds: 17.0,
      actual_end_seconds: 26.0,
      pre_roll_seconds: 3.0,
      post_roll_seconds: 4.0,
      source_duration_seconds: 60.0,
      clip_duration_seconds: 9.0,
      video_width: 1280,
      video_height: 720,
      fps: 25.0,
      file_size_bytes: 3800000,
      has_radar_overlay: false,
      radar_status: 'unavailable',
      radar_notes: 'Insufficient pitch-mapped keypoints during event window',
      status: 'completed',
      error_message: null,
      video_url: '/api/jobs/job-phase5/replays/rep-unavail/video',
      download_url: '/api/jobs/job-phase5/replays/rep-unavail/download',
      created_at: '2026-10-16T12:05:00Z',
    },
    {
      replay_id: 'rep-failed',
      job_id: 'job-phase5',
      event_id: 'event-001',
      event_type: 'combined_attack_transition',
      team: 'team_a',
      team_name: 'Team A',
      confidence_score: 0.92,
      confidence_level: 'high',
      event_start_seconds: 10.0,
      event_peak_seconds: 11.5,
      event_end_seconds: 13.0,
      requested_start_seconds: 7.0,
      requested_end_seconds: 17.0,
      actual_start_seconds: 7.0,
      actual_end_seconds: 17.0,
      pre_roll_seconds: 3.0,
      post_roll_seconds: 4.0,
      source_duration_seconds: 60.0,
      clip_duration_seconds: 10.0,
      video_width: null,
      video_height: null,
      fps: null,
      file_size_bytes: 0,
      has_radar_overlay: true,
      radar_status: 'disabled',
      radar_notes: null,
      status: 'failed',
      error_message: 'Transcoder process timed out',
      video_url: '/api/jobs/job-phase5/replays/rep-failed/video',
      download_url: '/api/jobs/job-phase5/replays/rep-failed/download',
      created_at: '2026-10-16T12:10:00Z',
    },
  ]

  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.getEvents).mockResolvedValue(mockEvents)
    vi.mocked(api.getEventsSummary).mockResolvedValue(mockSummary)
    vi.mocked(api.getReplays).mockResolvedValue({ job_id: 'job-phase5', total_replays: 0, replays: [] })
  })

  it('renders replay toolbar and allows selecting and deselecting events', async () => {
    render(<AttackTransitionsSection jobId="job-phase5" eventsSummary={mockSummary} />)

    await waitFor(() => {
      expect(screen.getByText('event-001')).toBeTruthy()
    })

    // Check toolbar elements
    expect(screen.getByText(/Select All/i)).toBeTruthy()
    expect(screen.getByLabelText(/Tactical Radar Overlay/i)).toBeTruthy()
    const exportBtn = screen.getByRole('button', { name: /Export Replays \(0\)/i })
    expect(exportBtn.hasAttribute('disabled')).toBe(true)

    // Select event-001 via checkbox
    const checkbox1 = screen.getByLabelText('Select event event-001')
    fireEvent.click(checkbox1)

    // Export button should now be enabled for 1 event
    expect(screen.getByRole('button', { name: /Export Replays \(1\)/i }).hasAttribute('disabled')).toBe(false)

    // Select all button
    const selectAllBtn = screen.getByRole('button', { name: /Select All/i })
    fireEvent.click(selectAllBtn)
    expect(screen.getByRole('button', { name: /Export Replays \(2\)/i }).hasAttribute('disabled')).toBe(false)

    // Deselect all
    const deselectBtn = screen.getByRole('button', { name: /Deselect All/i })
    fireEvent.click(deselectBtn)
    expect(screen.getByRole('button', { name: /Export Replays \(0\)/i }).hasAttribute('disabled')).toBe(true)
  })

  it('triggers replay generation with configured pre/post-roll and radar flag', async () => {
    vi.mocked(api.generateReplays).mockResolvedValue({
      job_id: 'job-phase5',
      total_replays: 1,
      replays: [mockReplays[0]],
    })

    render(<AttackTransitionsSection jobId="job-phase5" eventsSummary={mockSummary} />)

    await waitFor(() => {
      expect(screen.getByText('event-001')).toBeTruthy()
    })

    // Select event-001
    const checkbox1 = screen.getByLabelText('Select event event-001')
    fireEvent.click(checkbox1)

    // Click Export Replays
    const exportBtn = screen.getByRole('button', { name: /Export Replays \(1\)/i })
    fireEvent.click(exportBtn)

    await waitFor(() => {
      expect(api.generateReplays).toHaveBeenCalledWith('job-phase5', {
        event_ids: ['event-001'],
        pre_roll_seconds: 3.0,
        post_roll_seconds: 4.0,
        include_radar: true,
      })
    })
  })

  it('renders gallery with completed, radar-unavailable, and failed states', async () => {
    const onDelete = vi.fn()
    const onRetry = vi.fn()

    render(
      <ReplaysGallery
        jobId="job-phase5"
        replays={mockReplays}
        onDeleteReplay={onDelete}
        onRetryReplay={onRetry}
      />
    )

    // Verify 3 replays rendered
    expect(screen.getByText(/Generated Replay Clips/i)).toBeTruthy()
    expect(screen.getByText('rep-completed')).toBeTruthy()
    expect(screen.getByText('rep-unavail')).toBeTruthy()
    expect(screen.getByText('rep-failed')).toBeTruthy()

    // Radar statuses
    expect(screen.getByText('Radar Overlaid')).toBeTruthy()
    expect(screen.getByText('Radar Unavailable')).toBeTruthy()

    // Failed error message
    expect(screen.getByText('Transcoder process timed out')).toBeTruthy()
  })

  it('opens video player when clicking Play Clip and handles deletion confirmation', async () => {
    const onDelete = vi.fn().mockResolvedValue(undefined)

    render(
      <ReplaysGallery
        jobId="job-phase5"
        replays={mockReplays}
        onDeleteReplay={onDelete}
      />
    )

    // Click Play Clip on the completed replay
    const playButtons = screen.getAllByRole('button', { name: /Play Clip/i })
    expect(playButtons.length).toBeGreaterThan(0)
    fireEvent.click(playButtons[0])

    // Video tag and active replay display should appear
    expect(screen.getByTitle('Close video player')).toBeTruthy()
    expect(screen.getByText(/Download MP4/i)).toBeTruthy()

    // Trigger delete confirmation for rep-completed
    const deleteBtn = screen.getByRole('button', { name: 'Delete replay rep-completed' })
    fireEvent.click(deleteBtn)

    // Confirm button appears
    const confirmBtn = screen.getByRole('button', { name: 'Confirm' })
    fireEvent.click(confirmBtn)

    await waitFor(() => {
      expect(onDelete).toHaveBeenCalledWith('rep-completed')
    })
  })

  it('renders empty state when replays list is empty', () => {
    const onDelete = vi.fn()

    render(
      <ReplaysGallery
        jobId="job-phase5"
        replays={[]}
        onDeleteReplay={onDelete}
      />
    )

    expect(screen.getByText(/No Replays Generated Yet/i)).toBeTruthy()
  })
})
