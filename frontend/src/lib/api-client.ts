import type {
  HealthResponse,
  JobCreateResponse,
  JobResultResponse,
  JobStatusResponse,
  MatchContextConfig,
  SpatialAnalyticsResult,
  TrackObservation,
} from '../types'
import { ApiError } from './errors'

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let errorDetail: unknown
    try {
      errorDetail = await res.json()
    } catch {
      try {
        errorDetail = await res.text()
      } catch {
        errorDetail = null
      }
    }
    const message =
      typeof errorDetail === 'object' && errorDetail !== null && 'detail' in errorDetail
        ? String((errorDetail as { detail: unknown }).detail)
        : `Request failed with status ${res.status}`
    throw new ApiError(message, res.status, errorDetail)
  }
  return res.json() as Promise<T>
}

export const api = {
  getBaseUrl(): string {
    return BASE_URL
  },

  async getHealth(): Promise<HealthResponse> {
    const res = await fetch(`${BASE_URL}/api/health`)
    return handleResponse<HealthResponse>(res)
  },

  async createJob(
    file: File,
    calibrationFile?: File | null,
    matchContext?: MatchContextConfig | null,
  ): Promise<JobCreateResponse> {
    const formData = new FormData()
    formData.append('file', file)
    if (calibrationFile) {
      formData.append('calibration_file', calibrationFile)
    }
    if (matchContext) {
      formData.append('match_context', JSON.stringify(matchContext))
    }

    const res = await fetch(`${BASE_URL}/api/jobs`, {
      method: 'POST',
      body: formData,
    })
    return handleResponse<JobCreateResponse>(res)
  },

  async getJobStatus(jobId: string): Promise<JobStatusResponse> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}`)
    return handleResponse<JobStatusResponse>(res)
  },

  async getJobResults(jobId: string): Promise<JobResultResponse> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/results`)
    return handleResponse<JobResultResponse>(res)
  },

  async getObservations(jobId: string): Promise<TrackObservation[]> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/observations`)
    return handleResponse<TrackObservation[]>(res)
  },

  async getMatchContext(jobId: string): Promise<MatchContextConfig> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/context`)
    return handleResponse<MatchContextConfig>(res)
  },

  async updateMatchContext(
    jobId: string,
    context: MatchContextConfig,
  ): Promise<SpatialAnalyticsResult> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/context`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(context),
    })
    return handleResponse<SpatialAnalyticsResult>(res)
  },

  async getSpatialAnalytics(jobId: string): Promise<SpatialAnalyticsResult> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/spatial-analytics`)
    return handleResponse<SpatialAnalyticsResult>(res)
  },

  getVideoUrl(jobId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/video`
  },

  getObservationsUrl(jobId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/observations`
  },

  getPitchDiagramUrl(jobId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/pitch-diagram`
  },

  getSpatialAnalyticsUrl(jobId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/spatial-analytics`
  },
}
