import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { api } from '../lib/api-client'
import { ApiError, parseErrorMessage } from '../lib/errors'

describe('API Client', () => {
  const originalFetch = globalThis.fetch

  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    globalThis.fetch = originalFetch
  })

  it('fetches health status successfully', async () => {
    const mockHealth = {
      status: 'ok',
      device: 'cuda',
      model_ready: true,
      version: '0.1.0',
    }
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockHealth,
    })

    const result = await api.getHealth()
    expect(result).toEqual(mockHealth)
    expect(globalThis.fetch).toHaveBeenCalledWith('/api/health')
  })

  it('submits a video job with multipart form data', async () => {
    const mockResponse = { job_id: 'test-job-123', status: 'queued' }
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockResponse,
    })

    const videoFile = new File(['dummy-content'], 'match.mp4', { type: 'video/mp4' })
    const calFile = new File(['{"points":[]}'], 'cal.json', { type: 'application/json' })

    const result = await api.createJob(videoFile, calFile)
    expect(result).toEqual(mockResponse)

    expect(globalThis.fetch).toHaveBeenCalledWith('/api/jobs', expect.objectContaining({
      method: 'POST',
      body: expect.any(FormData),
    }))
  })

  it('handles backend error responses correctly with ApiError', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 415,
      json: async () => ({ detail: "Unsupported file type '.txt'" }),
    })

    const textFile = new File(['hello'], 'test.txt', { type: 'text/plain' })
    await expect(api.createJob(textFile)).rejects.toThrow("Unsupported file type '.txt'")
  })

  it('formats endpoint URLs correctly', () => {
    expect(api.getVideoUrl('abc-123')).toBe('/api/jobs/abc-123/video')
    expect(api.getObservationsUrl('abc-123')).toBe('/api/jobs/abc-123/observations')
    expect(api.getPitchDiagramUrl('abc-123')).toBe('/api/jobs/abc-123/pitch-diagram')
  })

  it('parses error messages from various structures', () => {
    const err1 = new ApiError('Direct message', 400, { detail: 'Validation failed' })
    expect(parseErrorMessage(err1)).toBe('Validation failed')

    const err2 = new ApiError('Direct message', 422, {
      detail: [{ msg: 'Field required' }],
    })
    expect(parseErrorMessage(err2)).toBe('Field required')

    const err3 = new Error('Generic error')
    expect(parseErrorMessage(err3)).toBe('Generic error')
  })
})
