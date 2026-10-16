import type {
  AttackTransitionEvent,
  ControlEstimate,
  EventDetectionSummary,
  HealthResponse,
  JobCreateResponse,
  JobResultResponse,
  JobStatusResponse,
  MatchContextConfig,
  ReplayDeleteResponse,
  ReplayGenerateRequest,
  ReplayListResponse,
  ReplayMetadata,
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

  getPitchDiagramUrl(
    jobId: string,
    params?: {
      frame_index?: number
      timestamp?: number
      show_trails?: boolean
      trail_seconds?: number
      draw_mode?: 'current' | 'trails' | 'heatmap'
    },
  ): string {
    const url = new URL(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/pitch-diagram`, window.location.origin)
    if (params?.frame_index !== undefined) {
      url.searchParams.set('frame_index', String(params.frame_index))
    }
    if (params?.timestamp !== undefined) {
      url.searchParams.set('timestamp', String(params.timestamp))
    }
    if (params?.show_trails !== undefined) {
      url.searchParams.set('show_trails', String(params.show_trails))
    }
    if (params?.trail_seconds !== undefined) {
      url.searchParams.set('trail_seconds', String(params.trail_seconds))
    }
    if (params?.draw_mode !== undefined) {
      url.searchParams.set('draw_mode', params.draw_mode)
    }
    return url.pathname + url.search
  },

  getSpatialAnalyticsUrl(jobId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/spatial-analytics`
  },

  async getEventsSummary(jobId: string): Promise<EventDetectionSummary> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/events/summary`)
    return handleResponse<EventDetectionSummary>(res)
  },

  async getEvents(
    jobId: string,
    params?: {
      event_type?: string
      team?: string
      confidence?: string
      limit?: number
      offset?: number
    }
  ): Promise<AttackTransitionEvent[]> {
    const searchParams = new URLSearchParams()
    if (params?.event_type && params.event_type !== 'all') {
      searchParams.set('event_type', params.event_type)
    }
    if (params?.team && params.team !== 'all') {
      searchParams.set('team', params.team)
    }
    if (params?.confidence && params.confidence !== 'all') {
      searchParams.set('confidence', params.confidence)
    }
    if (params?.limit !== undefined) {
      searchParams.set('limit', String(params.limit))
    }
    if (params?.offset !== undefined) {
      searchParams.set('offset', String(params.offset))
    }
    const qs = searchParams.toString()
    const url = `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/events${qs ? `?${qs}` : ''}`
    const res = await fetch(url)
    return handleResponse<AttackTransitionEvent[]>(res)
  },

  async getEventDetail(jobId: string, eventId: string): Promise<AttackTransitionEvent> {
    const res = await fetch(
      `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/events/${encodeURIComponent(eventId)}`
    )
    return handleResponse<AttackTransitionEvent>(res)
  },

  async getControlEstimates(jobId: string): Promise<ControlEstimate[]> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/control`)
    return handleResponse<ControlEstimate[]>(res)
  },

  getEventsUrl(jobId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/events`
  },

  async generateReplays(jobId: string, req: ReplayGenerateRequest): Promise<ReplayListResponse> {
    const res = await fetch(`${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/replays`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    })
    return handleResponse<ReplayListResponse>(res)
  },

  async getReplays(
    jobId: string,
    params?: {
      status?: string
      event_id?: string
      limit?: number
      offset?: number
    }
  ): Promise<ReplayListResponse> {
    const searchParams = new URLSearchParams()
    if (params?.status && params.status !== 'all') {
      searchParams.set('status', params.status)
    }
    if (params?.event_id) {
      searchParams.set('event_id', params.event_id)
    }
    if (params?.limit !== undefined) {
      searchParams.set('limit', String(params.limit))
    }
    if (params?.offset !== undefined) {
      searchParams.set('offset', String(params.offset))
    }
    const qs = searchParams.toString()
    const url = `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/replays${qs ? `?${qs}` : ''}`
    const res = await fetch(url)
    return handleResponse<ReplayListResponse>(res)
  },

  async getReplayDetail(jobId: string, replayId: string): Promise<ReplayMetadata> {
    const res = await fetch(
      `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/replays/${encodeURIComponent(replayId)}`
    )
    return handleResponse<ReplayMetadata>(res)
  },

  getReplayVideoUrl(jobId: string, replayId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/replays/${encodeURIComponent(replayId)}/video`
  },

  getReplayDownloadUrl(jobId: string, replayId: string): string {
    return `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/replays/${encodeURIComponent(replayId)}/download`
  },

  async deleteReplay(jobId: string, replayId: string): Promise<ReplayDeleteResponse> {
    const res = await fetch(
      `${BASE_URL}/api/jobs/${encodeURIComponent(jobId)}/replays/${encodeURIComponent(replayId)}`,
      { method: 'DELETE' }
    )
    return handleResponse<ReplayDeleteResponse>(res)
  },
}

