# MatchPulse — Detailed Phased Project Plan

**Constraint:** 8-hour hackathon  
**Goal:** Deliver a complete football video analysis workflow using compatible pretrained models, then add evidence-backed attacking-transition insights. This is a plan, not a claim that the project has already been implemented or tested.

## 1. Product vision

MatchPulse accepts a football video, detects and tracks players and the ball, assigns team labels where possible, renders an annotated video, and identifies candidate match moments for review.

### Differentiator: Attack Transition Finder

- Estimate likely team control only when ball and player observations are sufficiently reliable.
- Smooth estimates across frames and preserve an explicit `unknown` state.
- Detect candidate control changes.
- Detect forward progression and attacking-zone entry only when pitch mapping is reliable.
- Create timestamped replay clips with evidence and uncertainty.

These are candidate events, not verified tackles, interceptions, counterattacks, shots or scoring chances. Ball proximity alone does not prove possession.

## 2. Scope and priorities

### P0 — Required baseline
- Load and validate a football video.
- Detect players and ball with pretrained weights.
- Track players with persistent IDs.
- Classify teams where visual evidence supports it.
- Display ball detections and movement trails.
- Export an annotated MP4.
- Save normalized observations and timestamps.

### P1 — Differentiating feature
- Estimate likely control with an unknown state.
- Smooth control estimates over time.
- Detect candidate control changes.
- Create replay clips around candidate events.
- Show an event timeline with evidence and confidence indicators.

### P2 — Only if the baseline is stable
- Pitch-coordinate normalization.
- Forward-progression events.
- Final-third or penalty-area entry events.
- Team summary charts and CSV/JSON export.
- Pitch radar.

### Explicit non-goals
No training from scratch, guaranteed re-identification across camera cuts, guaranteed possession truth from proximity, automatic referee decisions, unsupported claims about goals/fouls/tackles, elaborate cloud infrastructure, or an LLM solely to describe deterministic events.

## 3. Architecture

```text
React + TypeScript + Vite
    | HTTP upload / job status / results
    v
FastAPI backend
    |-- video validation and job management
    |-- pretrained football detection models
    |-- player tracking and team classification
    |-- normalized frame observations
    |-- MatchPulse analytics
    |     |-- likely-control estimation
    |     |-- temporal smoothing
    |     |-- candidate event detection
    |     |-- evidence and uncertainty
    |-- annotation and replay extraction
    v
JSON metadata + annotated MP4 + event clips
    v
React dashboard and video review
```

### Engineering principles
- Keep model inference in Python.
- Start with batch processing, not live streaming or WebSockets.
- Process one analysis job at a time for the MVP.
- Separate raw detections from derived analytics.
- Use documented timestamps and coordinate conventions.
- Preserve missing values; never invent observations.
- Frontend metrics must come from actual backend results.
- Keep a known-good sample and outputs for the presentation.

## 4. Technology stack

### Computer vision
- Python 3.11 as a conservative environment choice.
- PyTorch installed with the official build matching the machine's GPU and driver.
- Roboflow Sports Soccer example as the baseline.
- Compatible football-specific pretrained player, ball and pitch weights, subject to availability and license checks.
- Existing tracking and team-classification utilities where they work.
- OpenCV for video processing and rendering.
- FFmpeg for replay clips.
- NumPy and the reference pipeline's required dependencies.

### Backend
- FastAPI, Pydantic, filesystem artifacts and a simple in-memory job registry.
- Local development CORS restricted to the frontend origin.
- Safe upload validation and safe output-file serving.

### Frontend
- Node.js 24 LTS.
- Matching React and ReactDOM 19.x versions.
- TypeScript, Vite and pnpm.
- Tailwind CSS v4 using its official Vite integration.
- shadcn/ui for accessible UI primitives.
- TanStack Query v5 for job polling.
- Recharts for compact charts and Lucide React for icons.
- React Router only if multiple routes are needed.
- React Hook Form and Zod only if configuration forms justify them.

### Compatibility policy
Version numbers discussed in planning are candidates, not a verified lockfile. First run the soccer reference implementation successfully, record exact versions, then freeze the environment. Do not blindly force newer Ultralytics, OpenCV or model architectures into the existing pipeline. Compatible football-specific weights matter more than the newest generic architecture. Check code and model licenses before distribution.

## 5. Suggested repository layout

```text
matchpulse/
├── README.md
├── PROJECT_PLAN.md
├── .gitignore
├── .env.example
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── schemas.py
│   │   ├── jobs.py
│   │   ├── api/
│   │   │   ├── routes_health.py
│   │   │   ├── routes_jobs.py
│   │   │   └── routes_results.py
│   │   └── services/
│   │       ├── video_validation.py
│   │       ├── soccer_pipeline.py
│   │       ├── observations.py
│   │       ├── pitch_mapping.py
│   │       ├── possession.py
│   │       ├── event_detection.py
│   │       ├── rendering.py
│   │       └── replay_export.py
│   └── tests/
│       ├── test_video_validation.py
│       ├── test_possession.py
│       ├── test_event_detection.py
│       ├── test_replay_export.py
│       └── test_api_contracts.py
└── frontend/
    ├── package.json
    ├── pnpm-lock.yaml
    ├── src/
    │   ├── api/
    │   ├── components/
    │   ├── pages/
    │   ├── types/
    │   ├── App.tsx
    │   └── main.tsx
    └── tests/
```

Create modules as functionality is implemented; do not spend hackathon time generating empty files.

## 6. API contract

### `GET /api/health`
Returns API status, inference device and model readiness.

```json
{"status":"ok","device":"cuda","model_ready":true}
```

### `POST /api/jobs`
Accepts multipart video upload and optional configuration. Validate extension, file size, decodability and duration. Return HTTP 202 with a generated job ID.

```json
{"job_id":"generated-id","status":"queued"}
```

### `GET /api/jobs/{job_id}`
Returns `queued`, `processing`, `completed` or `failed`, plus stage and approximate progress where available.

```json
{"job_id":"generated-id","status":"processing","progress":35,"stage":"tracking"}
```

### `GET /api/jobs/{job_id}/results`
Returns actual results only when processing is complete.

```json
{
  "job_id":"generated-id",
  "video":"/outputs/annotated.mp4",
  "summary":{
    "frames_processed":0,
    "duration_seconds":0,
    "team_a_control_percent":null,
    "team_b_control_percent":null,
    "unknown_percent":null
  },
  "events":[]
}
```

The zeros and nulls above are schema examples, not match results. Actual values must be computed. Unavailable metrics should remain `null`.

### Event record
```json
{
  "event_id":"event-001",
  "type":"candidate_control_change",
  "start_seconds":18.4,
  "end_seconds":25.1,
  "team":"team_b",
  "confidence":0.74,
  "evidence":{
    "valid_ball_observation_ratio":0.82,
    "pitch_mapping_available":false,
    "rule":"sustained_nearest_player_team_change"
  },
  "clip_url":"/outputs/event-001.mp4"
}
```

This is an illustrative contract. Confidence is not a calibrated probability unless calibration is performed. Serve output files from a controlled output directory; never accept arbitrary filesystem paths.

## 7. Phased execution plan

### Phase 0 — Feasibility gate and environment (00:00–00:45)
**Tasks**
- Inspect the actual clip: duration, resolution, frame rate, camera cuts and ball visibility.
- Create Python 3.11 environment.
- Install the documented reference pipeline and compatible dependencies.
- Verify model weights and GPU availability.
- Run inference on representative frames.

**Acceptance criteria**
- At least one frame processes successfully.
- Player detections are visible.
- Ball detection is manually inspected.
- Versions are recorded.
- Decide whether pitch mapping is feasible.

**Stop-loss:** If setup is blocked at 45 minutes, simplify the environment or use a short clip. Do not start custom training.

### Phase 1 — Core video pipeline (00:45–02:30)
**Tasks**
- Read frames and preserve timestamps.
- Run pretrained player/referee and ball detectors.
- Track players and record IDs.
- Classify teams where possible.
- Render boxes, IDs, labels and recent trails.
- Export annotated MP4.
- Save normalized observations to JSONL or another simple format.

**Acceptance criteria**
- A short clip processes end-to-end.
- MP4 plays and has plausible duration.
- IDs/team labels are visible.
- Missing ball detections remain missing rather than fabricated.
- Observations can be reloaded without rerunning inference.

**Defer:** frontend polish, advanced analytics, custom training and cross-camera identity continuity.

### Phase 2 — Observations and pitch mapping (02:30–03:30)
**Tasks**
- Define frame index, timestamp, object type, track ID, team, bounding box, confidence and optional pitch coordinates.
- Define player footpoint calculation.
- Use pitch calibration only if available and stable.
- Configure attack direction manually if needed.
- Flag unreliable calibration.

**Acceptance criteria**
- Coordinate conventions are documented.
- Timestamp and frame index are consistent.
- Core tracking still works without pitch coordinates.
- Pitch-dependent events are disabled when calibration fails.

### Phase 3 — MatchPulse analytics (03:30–05:00)
**Likely-control estimate**
- Associate reliable ball observations with nearby tracked player footpoints.
- Require a maximum configurable distance.
- Leave controller unknown if no plausible candidate exists.
- Map player team to provisional control.
- Smooth over a short temporal window.
- Measure valid-observation coverage.

**Candidate control changes**
- Detect team changes in estimated control.
- Require persistence for a configurable duration.
- Apply cooldown to prevent duplicate events.
- Record timestamps, rules and observation coverage.
- Label as candidate control changes, not verified tackles/interceptions.

**Forward progression**
- Enable only with reliable pitch mapping and known attack direction.
- Measure forward displacement over a configurable window.
- Rank candidate moments using progression plus a recent control change.
- Do not call it a counterattack without stronger evidence.

**Attacking-zone entry**
- Define final-third/penalty-area polygons in pitch coordinates.
- Require reliable observations across the entry.
- Smooth boundary flicker and reject ambiguous cases.

**Acceptance criteria**
- Unit tests cover stable control, team changes, missing ball, ambiguous proximity and flickering.
- Event times map to source frames.
- No event is emitted from wholly missing observations.
- Spatial events require pitch mapping.
- Thresholds are configurable.

### Phase 4 — Replay generation (05:00–05:30; parallelize if possible)
**Tasks**
- Extract a configurable interval before/after each event.
- Clamp clip boundaries to video duration.
- Use predictable filenames and event IDs.
- Verify clips play and correspond to the correct moment.

**Acceptance criteria**
- Correct clip linked to each event.
- Clip decodes and plays.
- Failed clip extraction does not fail the whole analysis.

### Phase 5 — FastAPI integration (04:45–05:45; overlap with other work)
**Tasks**
- Implement health, upload, job status and results endpoints.
- Validate uploads and generate server-side filenames.
- Run analysis as a background job.
- Return stage-based progress and human-readable errors.
- Store artifacts in configured directories.
- Configure local CORS.
- Restrict output serving to the output directory.

**Acceptance criteria**
- Upload returns a job ID promptly.
- UI can poll job status.
- Completed jobs expose valid results.
- Failed jobs surface an understandable error.
- Arbitrary local paths cannot be requested.

An in-memory job registry is adequate for the hackathon; avoid Redis, queues and a database unless there is a concrete requirement.

### Phase 6 — React frontend (05:00–06:15)
**Analyze page**
- Video upload, validation, start action, processing stage and error state.
- Prevent duplicate submissions while a job is active.

**Results page**
- Annotated video.
- Processing duration and available summary metrics.
- Control timeline only when coverage is sufficient.
- Candidate events and replay links.
- Clear uncertainty/unavailable states.
- Downloads for annotated video and event clips.

**Acceptance criteria**
- Upload → processing → results works end-to-end.
- Loading, empty, failed and completed states exist.
- All metrics come from the backend.
- UI is usable at the demo screen size.

**Compatibility:** Node.js 24 LTS, matching React/ReactDOM 19.x, Vite, TypeScript, pnpm, Tailwind CSS v4, TanStack Query v5. Commit the lockfile and verify package compatibility before freezing versions.

### Phase 7 — Validation and presentation (06:15–08:00)
- [ ] Video loads and completes analysis.
- [ ] Player boxes and IDs render.
- [ ] Team labels appear where possible.
- [ ] Ball detection inspected manually.
- [ ] Missing observations handled honestly.
- [ ] Event timestamps match source video.
- [ ] Replay clips correspond to events.
- [ ] No hard-coded analytics.
- [ ] Frontend handles API errors.
- [ ] Demo can run from a documented clean start.
- [ ] Known-good local video, results and clips are available offline.

**Presentation sequence:** problem → input video → tracking overlay → team/ball visualization → candidate event → evidence → replay → limitations and next steps.

**Freeze rule:** Stop adding features at 07:00. Fix blockers, verify the demo and rehearse.

## 8. Testing plan

Keep analytics tests independent from model inference.

### Possession tests
- Ball near a tracked player.
- Ball far from all players.
- Missing ball observation.
- Unknown team label.
- Similar distance to opposing players.
- Flickering team estimates.

### Event tests
- Sustained change emits one event.
- Brief switch does not emit an event.
- Cooldown prevents duplicates.
- No event from missing observations.
- Forward progression disabled without pitch coordinates.
- Zone boundary and missing-frame cases.

### Replay tests
- Event mid-video, at start and at end.
- Invalid timestamp.
- FFmpeg unavailable.
- Output clip exists and decodes.

### API tests
- Unsupported type and corrupt video.
- Unknown job ID.
- Poll queued/processing jobs.
- Request results before completion.
- Inference failure.
- Output path traversal.

### Manual validation
Inspect clear players, overlaps, visible and occluded ball, camera cuts, a likely control change and a potential zone entry. Do not claim formal model accuracy without ground-truth annotations. Report observed processing speed and failure cases.

## 9. Team allocation

| Role | Ownership | Output contract |
|---|---|---|
| CV engineer | Models, tracking, annotation | Normalized observations and video |
| Analytics engineer | Control, events, pitch mapping | Event JSON and evidence |
| Backend engineer | FastAPI, jobs, artifacts | Documented API |
| Frontend/integration engineer | React, polling, review, demo | Functional dashboard |

For a smaller team, combine backend and analytics or frontend and integration. Agree on observation/event schemas early.

## 10. Git and change management

Commit each coherent, tested change:
1. `chore: scaffold matchpulse repository`
2. `chore: pin compatible vision environment`
3. `feat: integrate soccer detection and tracking baseline`
4. `feat: export normalized tracking observations`
5. `feat: add possession estimation with unknown state`
6. `feat: detect candidate attack transitions`
7. `feat: export event replay clips`
8. `feat: add FastAPI analysis endpoints`
9. `feat: build React upload and results flow`
10. `test: cover analytics and replay edge cases`
11. `docs: add setup and demo instructions`

Do not commit large videos, model weights, credentials, `.env`, virtual environments or `node_modules`.

## 11. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Ball missed by model | Shorter clip with visible ball; use supported football-specific weights; restrict analytics to valid intervals |
| GPU memory pressure | Reduce resolution/frame sampling and avoid concurrent model loading |
| ID switches | Avoid jersey-number identity claims; keep player identity claims modest |
| Team clustering fails | Inspect jersey crops; allow manual team-color override if time permits |
| Pitch mapping fails | Keep image-coordinate trails and disable pitch-dependent insights |
| Possession unreliable | Show coverage/unknown intervals; omit misleading percentages |
| Dependency conflict | Restore last working environment; avoid broad upgrades |
| UI integration delayed | Deliver a simple functional React page showing MP4 and JSON results |
| Demo network/video failure | Keep known-good local video and results |

## 12. Definition of done

1. User can submit a supported football video.
2. Backend runs the selected pretrained pipeline.
3. Annotated MP4 shows detections, player IDs, team labels where available and observed ball detections.
4. Structured observations and timestamps are saved.
5. Candidate insights are generated only with adequate evidence.
6. At least one valid event can be opened as a correctly timestamped replay if the footage supports it.
7. React UI displays real backend output and handles failures.
8. Setup guide, tested demo path and limitations are documented.

If a feature cannot be validated on the supplied footage, mark it unavailable rather than simulate it.

## 13. Final strategy

Build the baseline first; differentiate through evidence-backed review:

1. Reliable detections and player tracking.
2. Team classification and ball tracking.
3. Annotated video export.
4. Candidate control-change and attacking-transition events.
5. Timestamped replay clips.
6. React dashboard with evidence and uncertainty.

Avoid fine-tuning, an LLM, live streaming or elaborate infrastructure unless the baseline is complete and a concrete need exists.

**Success means a judge can submit a video, see tracking results, select a candidate moment and inspect the exact supporting footage in a short, reliable demonstration.**
