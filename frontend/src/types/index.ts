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
  events_url?: string | null
  summary: TrackingSummary | null
  metadata: VideoMetadata | null
  match_context?: MatchContextConfig | null
  spatial_analytics?: SpatialAnalyticsResult | null
  events_summary?: EventDetectionSummary | null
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

// ── Phase 4: Attack Transition Finder ────────────────────────────────────────

export type EventType =
  | 'candidate_control_change'
  | 'rapid_forward_progression'
  | 'attacking_third_entry'
  | 'combined_attack_transition'

export type ConfidenceLevel = 'low' | 'medium' | 'high'

export interface ControlEstimate {
  frame_index: number
  timestamp_seconds: number
  controlling_team: string
  controlling_player_track_id?: number | null
  confidence: number
  ball_detected: boolean
  ball_mapped: boolean
  ball_distance_meters?: number | null
  ball_distance_pixels?: number | null
  is_ambiguous: boolean
  candidate_player_track_ids: number[]
  notes?: string
}

export interface TransitionEvidence {
  ball_detected_count: number
  ball_mapped_count: number
  valid_ball_ratio: number
  preceding_control_duration_seconds?: number | null
  succeeding_control_duration_seconds?: number | null
  preceding_team?: string | null
  succeeding_team?: string | null
  start_pitch_x?: number | null
  end_pitch_x?: number | null
  forward_progression_meters?: number | null
  average_progression_speed_mps?: number | null
  max_observed_speed_mps?: number | null
  mapping_coverage_ratio: number
  contributing_signals: string[]
  warnings: string[]
}

export interface AttackTransitionEvent {
  event_id: string
  event_type: EventType
  team: string
  team_name?: string
  start_seconds?: number
  peak_seconds?: number
  end_seconds?: number
  start_timestamp?: number
  peak_timestamp?: number
  end_timestamp?: number
  duration_seconds: number
  start_frame: number
  peak_frame: number
  end_frame: number
  confidence_score: number
  confidence_level: ConfidenceLevel
  mapping_quality?: string | null
  control_before?: string | null
  control_after?: string | null
  forward_progression_meters?: number | null
  evidence: TransitionEvidence
  detection_method?: string
  detection_notes?: string
}

export interface EventDetectionConfig {
  max_control_distance_meters: number
  max_control_distance_pixels: number
  min_control_duration_seconds: number
  rapid_progression_min_meters: number
  rapid_progression_min_speed_mps: number
  rapid_progression_max_time_window_seconds: number
  event_merge_window_seconds: number
  confidence_high_threshold: number
  confidence_medium_threshold: number
}

export interface EventDetectionSummary {
  job_id: string
  total_events?: number
  total_candidate_events?: number
  events_by_type: Record<string, number>
  events_by_team: Record<string, number>
  events_by_confidence?: Record<string, number>
  confidence_distribution?: Record<string, number>
  usable_ball_frame_pct?: number
  usable_ball_frame_ratio?: number
  mapping_coverage_pct?: number
  mapping_coverage_ratio?: number
  average_event_duration_seconds?: number
  events?: AttackTransitionEvent[]
  notes?: string
}

// ── Phase 5: Replay Generation & Export ──────────────────────────────────────

export type ReplayStatus = 'queued' | 'processing' | 'completed' | 'failed'
export type RadarStatus = 'rendered' | 'disabled' | 'unavailable'

export interface ReplayGenerateRequest {
  event_ids: string[]
  pre_roll_seconds?: number
  post_roll_seconds?: number
  include_radar?: boolean
}

export interface ReplayMetadata {
  replay_id: string
  job_id: string
  event_id: string
  event_type: EventType
  team: string
  team_name: string
  confidence_score: number
  confidence_level: ConfidenceLevel
  event_start_seconds: number
  event_peak_seconds: number
  event_end_seconds: number
  requested_start_seconds: number
  requested_end_seconds: number
  actual_start_seconds: number
  actual_end_seconds: number
  pre_roll_seconds: number
  post_roll_seconds: number
  source_duration_seconds: number
  clip_duration_seconds: number
  video_width?: number | null
  video_height?: number | null
  fps?: number | null
  file_size_bytes: number
  has_radar_overlay: boolean
  radar_status: RadarStatus
  radar_notes?: string | null
  status: ReplayStatus
  error_message?: string | null
  video_url: string
  download_url: string
  created_at: string
}

export interface ReplayListResponse {
  job_id: string
  total_replays: number
  replays: ReplayMetadata[]
}

export interface ReplayDeleteResponse {
  status: string
  replay_id: string
}

