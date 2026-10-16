/**
 * TypeScript contracts mirroring MatchPulse backend Pydantic schemas.
 */

export type JobStatus = 'queued' | 'processing' | 'completed' | 'failed'

export type ObjectClass = 'ball' | 'player' | 'goalkeeper' | 'referee' | 'unknown'

export type TeamLabel = 'team_a' | 'team_b' | 'unknown'

export type MappingStatus = 'mapped' | 'unmapped' | 'out_of_bounds' | 'invalid_calibration'

export interface BoundingBox {
  x1: number
  y1: number
  x2: number
  y2: number
}

export interface CalibrationPoint {
  pixel_x: number
  pixel_y: number
  pitch_x: number
  pitch_y: number
  name?: string | null
}

export interface PitchCalibration {
  points: CalibrationPoint[]
  reprojection_error_meters?: number | null
  homography_matrix?: number[][] | null
  is_valid: boolean
  error_message?: string | null
  pitch_length_meters: number
  pitch_width_meters: number
}

export interface TrackObservation {
  frame_index: number
  timestamp_seconds: number
  track_id: number | null
  object_class: ObjectClass
  team: TeamLabel
  bbox: BoundingBox
  confidence: number
  footpoint_x: number
  footpoint_y: number
  anchor_x?: number | null
  anchor_y?: number | null
  pitch_x?: number | null
  pitch_y?: number | null
  x_normalized?: number | null
  y_normalized?: number | null
  mapping_status?: MappingStatus
  mapping_confidence?: number | null
}

export interface VideoMetadata {
  width: number
  height: number
  fps: number
  frame_count: number | null
  duration_seconds: number | null
  codec?: string | null
}

export interface TrackingSummary {
  frames_processed: number
  duration_seconds: number | null
  total_observations: number
  player_tracks: number
  ball_detected_frames: number
  team_a_player_count: number
  team_b_player_count: number
  unknown_team_count: number
  processing_fps?: number | null
  calibration_status?: string | null
  reprojection_error?: number | null
  mapped_observations_count?: number | null
  mapping_coverage?: number | null
}

export interface JobCreateResponse {
  job_id: string
  status: JobStatus
}

export interface JobStatusResponse {
  job_id: string
  status: JobStatus
  progress: number
  stage: string
  error?: string | null
}

export interface JobResultResponse {
  job_id: string
  video_url: string | null
  observations_url: string | null
  summary: TrackingSummary | null
  metadata: VideoMetadata | null
}

export interface HealthResponse {
  status: string
  device: string
  model_ready: boolean
  version: string
}

export interface StoredJobItem {
  job_id: string
  filename: string
  created_at: string
  status: JobStatus
  progress?: number
  stage?: string
}
