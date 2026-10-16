import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { JobProgressPage } from '../pages/JobProgressPage'
import { api } from '../lib/api-client'
import { ApiError } from '../lib/errors'

vi.mock('../lib/api-client', () => ({
  api: {
    getJobStatus: vi.fn(),
  },
}))

function renderJobProgress(jobId: string) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[`/jobs/${jobId}`]}>
        <Routes>
          <Route path="/jobs/:jobId" element={<JobProgressPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('JobProgressPage', () => {
  it('displays processing state and progress bar', async () => {
    vi.mocked(api.getJobStatus).mockResolvedValue({
      job_id: 'job-123',
      status: 'processing',
      progress: 45,
      stage: 'team_warmup',
      error: null,
    })

    renderJobProgress('job-123')

    expect(await screen.findByText('45%')).toBeTruthy()
    expect(screen.getByText('Clustering Jersey Chromatic Features')).toBeTruthy()
    expect(screen.getByText('In progress')).toBeTruthy()
  })

  it('displays completed state with link to view analysis results', async () => {
    vi.mocked(api.getJobStatus).mockResolvedValue({
      job_id: 'job-123',
      status: 'completed',
      progress: 100,
      stage: 'completed',
      error: null,
    })

    renderJobProgress('job-123')

    expect(await screen.findByText('Tracking & Analysis Complete')).toBeTruthy()
    expect(screen.getAllByRole('button', { name: /view.*results/i }).length).toBeGreaterThan(0)
  })

  it('displays failed state with error description and retry option', async () => {
    vi.mocked(api.getJobStatus).mockResolvedValue({
      job_id: 'job-fail',
      status: 'failed',
      progress: 10,
      stage: 'failed',
      error: 'CUDA out of memory during inference stride',
    })

    renderJobProgress('job-fail')

    expect(await screen.findByText('Processing Execution Failed')).toBeTruthy()
    expect(screen.getByText('CUDA out of memory during inference stride')).toBeTruthy()
    expect(screen.getByRole('button', { name: /try another video/i })).toBeTruthy()
  })

  it('gracefully handles missing 404 in-memory expired state', async () => {
    vi.mocked(api.getJobStatus).mockRejectedValue(
      new ApiError("Job 'lost-job' not found.", 404, { detail: "Job 'lost-job' not found." })
    )

    renderJobProgress('lost-job')

    expect(await screen.findByText('Job Record Not Found (Expired State)')).toBeTruthy()
    expect(screen.getByText(/stores job status in-memory/i)).toBeTruthy()
  })
})
