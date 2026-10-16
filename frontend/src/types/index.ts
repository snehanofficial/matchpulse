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
  pitch_diagram_url?: string | null
  spatial_analytics_url?: string | null
  summary: TrackingSummary | null
  metadata: VideoMetadata | null
  match_context?: MatchContextConfig | null
  spatial_analytics?: SpatialAnalyticsResult | null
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

// ── Phase 3: Match Context & Spatial Analytics ──────────────────────────────

export type AttackingDirection = 'left_to_right' | 'right_to_left' | 'unknown'

export type PitchThird = 'defensive' | 'middle' | 'attacking' | 'unknown'

export interface MatchContextConfig {
  team_a_name: string
  team_b_name: string
  team_a_direction: AttackingDirection
  team_b_direction: AttackingDirection
  coordinate_orientation?: string
  max_plausible_speed_mps?: number
  max_ball_speed_mps?: number
  max_interpolation_interval_seconds?: number
  min_displacement_meters?: number
  pitch_length_meters?: number
  pitch_width_meters?: number
  defensive_third_boundary_meters?: number
  attacking_third_boundary_meters?: number
}

export interface MappingQualitySummary {
  total_observations: number
  mapped_observations: number
  unmapped_observations: number
  out_of_bounds_observations: number
  coverage_ratio: number
  discontinuities_detected: number
  calibration_status: string
  mean_reprojection_error_meters?: number | null
}

export interface ThirdDistribution {
  defensive_pct: number
  middle_pct: number
  attacking_pct: number
  unknown_pct?: number
}

export interface PlayerSpatialSummary {
  track_id: number
  team: string
  observations_count: number
  mapped_observations_count: number
  mapping_ratio: number
  total_distance_meters?: number | null
  max_speed_mps?: number | null
  max_speed_kmh?: number | null
  average_speed_mps?: number | null
  forward_progression_meters?: number | null
  third_distribution: ThirdDistribution
  centroid_pitch_x?: number | null
  centroid_pitch_y?: number | null
  discontinuities_detected: number
}

export interface TeamSpatialSummary {
  team: string
  team_name: string
  attacking_direction: AttackingDirection
  active_player_tracks: number
  mapped_observations_count: number
  mapping_coverage_ratio: number
  average_centroid_x?: number | null
  average_centroid_y?: number | null
  third_distribution: ThirdDistribution
  total_forward_progression_meters?: number | null
}

export interface BallSpatialSummary {
  detected_frames: number
  mapped_frames: number
  mapping_ratio: number
  total_distance_meters?: number | null
  max_speed_mps?: number | null
  max_speed_kmh?: number | null
  average_speed_mps?: number | null
  third_distribution: ThirdDistribution
  is_spatially_reliable: boolean
  evidence_notes: string
}

export interface SpatialAnalyticsResult {
  job_id: string
  match_context: MatchContextConfig
  mapping_quality: MappingQualitySummary
  team_summaries: Record<string, TeamSpatialSummary>
  player_summaries: PlayerSpatialSummary[]
  ball_summary?: BallSpatialSummary | null
}
