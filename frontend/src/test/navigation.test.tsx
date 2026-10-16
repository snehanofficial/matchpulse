import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AppRoutes } from '../app/router'

// Mock api methods to prevent network requests during navigation unit tests
vi.mock('../lib/api-client', () => ({
  api: {
    getBaseUrl: () => '',
    getHealth: vi.fn().mockResolvedValue({
      status: 'ok',
      device: 'cpu',
      model_ready: true,
      version: '0.1.0',
    }),
    getJobStatus: vi.fn().mockResolvedValue({
      job_id: 'test-job',
      status: 'completed',
      progress: 100,
      stage: 'completed',
    }),
    getJobResults: vi.fn().mockResolvedValue({
      job_id: 'test-job',
      video_url: '/api/jobs/test-job/video',
      observations_url: '/api/jobs/test-job/observations',
      summary: {
        frames_processed: 100,
        duration_seconds: 4.0,
        total_observations: 200,
        player_tracks: 10,
        ball_detected_frames: 80,
        team_a_player_count: 90,
        team_b_player_count: 90,
        unknown_team_count: 20,
      },
      metadata: {
        width: 1920,
        height: 1080,
        fps: 25.0,
        frame_count: 100,
        duration_seconds: 4.0,
      },
    }),
    getObservations: vi.fn().mockResolvedValue([]),
    getVideoUrl: (id: string) => `/api/jobs/${id}/video`,
    getObservationsUrl: (id: string) => `/api/jobs/${id}/observations`,
    getPitchDiagramUrl: (id: string) => `/api/jobs/${id}/pitch-diagram`,
  },
}))

function renderWithRoute(route: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[route]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('Application Navigation & Routing', () => {
  it('navigates to Overview page on "/"', async () => {
    renderWithRoute('/')
    expect(await screen.findByText('Football Video Analysis Workstation')).toBeTruthy()
    expect(screen.getByText('Recent Analysis Sessions')).toBeTruthy()
  })

  it('navigates to Analyze Video page on "/analyze"', async () => {
    renderWithRoute('/analyze')
    expect(await screen.findByText('Analyze Football Video')).toBeTruthy()
    expect(screen.getByText(/drag and drop match footage/i)).toBeTruthy()
  })

  it('navigates to Pitch Calibration page on "/calibration"', async () => {
    renderWithRoute('/calibration')
    expect(await screen.findByText('Pitch Calibration & Tactical Mapping')).toBeTruthy()
    expect(screen.getByText('Canonical Pitch Coordinate Specifications')).toBeTruthy()
  })

  it('navigates to Settings page on "/settings"', async () => {
    renderWithRoute('/settings')
    expect(await screen.findByText('Settings & System Diagnostics')).toBeTruthy()
    expect(screen.getByText('FastAPI Backend Inference Engine')).toBeTruthy()
  })

  it('navigates to Job Progress page on "/jobs/:jobId"', async () => {
    renderWithRoute('/jobs/test-job-999')
    expect(await screen.findByText('Processing Match Footage')).toBeTruthy()
  })
})
