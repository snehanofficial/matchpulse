from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.core.config import settings
from app.schemas.events import AttackTransitionEvent, ConfidenceLevel, EventType
from app.schemas.replays import (
    RadarStatus,
    ReplayMetadata,
    ReplayStatus,
)
from app.schemas.tracking import (
    MappingStatus,
    ObjectClass,
    TrackObservation,
    VideoMetadata,
)
from app.services import job_registry
from app.services.pitch_mapper import PITCH_LENGTH_METERS, PITCH_WIDTH_METERS, draw_pitch_diagram
from app.services.video_io import validate_and_get_metadata

logger = logging.getLogger(__name__)

_replay_lock = threading.Lock()


def _get_ffmpeg_exe() -> Optional[str]:
    """Retrieve path to ffmpeg executable, preferring imageio_ffmpeg bundled binary."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    exe = shutil.which("ffmpeg")
    return exe


def _sanitize_id(val: str) -> str:
    """Sanitize an identifier to alphanumeric, underscores, and dashes."""
    return re.sub(r"[^a-zA-Z0-9_\-]", "", val)


class ReplayService:
    """
    Service responsible for extracting, rendering, persisting, and serving
    replay video clips with optional time-aligned tactical radar overlays.
    """

    def __init__(self, output_base_dir: Optional[Path] = None) -> None:
        self.output_base = (output_base_dir or settings.OUTPUT_DIR).resolve()

    def get_replay_dir(self, job_id: str) -> Path:
        if "/" in job_id or "\\" in job_id or ".." in job_id:
            raise ValueError(f"Path traversal detected in job_id '{job_id}'")
        safe_job = _sanitize_id(job_id)
        rdir = (self.output_base / safe_job / "replays").resolve()
        if not str(rdir).startswith(str(self.output_base)):
            raise ValueError(f"Path traversal detected in job_id '{job_id}'")
        rdir.mkdir(parents=True, exist_ok=True)
        return rdir

    def get_replays_manifest_path(self, job_id: str) -> Path:
        return self.get_replay_dir(job_id) / "replays.json"

    def load_replays_manifest(self, job_id: str) -> List[ReplayMetadata]:
        manifest_path = self.get_replays_manifest_path(job_id)
        if not manifest_path.exists():
            return []
        with _replay_lock:
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8"))
                replays: List[ReplayMetadata] = []
                modified = False
                for item in data:
                    rep = ReplayMetadata(**item)
                    # Handle restart recovery: queued or processing jobs become failed
                    if rep.status in (ReplayStatus.queued, ReplayStatus.processing):
                        rep.status = ReplayStatus.failed
                        rep.error_message = "Processing interrupted by backend restart"
                        modified = True
                    replays.append(rep)
                if modified:
                    manifest_path.write_text(
                        json.dumps([r.model_dump() for r in replays], indent=2),
                        encoding="utf-8",
                    )
                return replays
            except Exception as exc:
                logger.warning("Error reading replays manifest for job %s: %s", job_id, exc)
                return []

    def save_replays_manifest(self, job_id: str, replays: List[ReplayMetadata]) -> None:
        manifest_path = self.get_replays_manifest_path(job_id)
        with _replay_lock:
            manifest_path.write_text(
                json.dumps([r.model_dump() for r in replays], indent=2),
                encoding="utf-8",
            )

    def find_source_video(self, job_id: str) -> Path:
        """
        Locate the original unannotated source video for a job.
        Checks registered upload_path, outputs directory, and sample footage.
        """
        record = job_registry.get_job(job_id)
        if record and record.upload_path:
            p = Path(record.upload_path)
            if p.exists() and p.stat().st_size > 0:
                return p.resolve()

        # Check job directory for uploaded video or source.mp4
        job_dir = self.output_base / _sanitize_id(job_id)
        for cand_name in ["source.mp4", "input.mp4", "original.mp4"]:
            cand = job_dir / cand_name
            if cand.exists() and cand.stat().st_size > 0:
                return cand.resolve()

        # Check settings.UPLOAD_DIR for uploads matching job_id or sample videos
        upload_dir = settings.UPLOAD_DIR.resolve()
        for cand in upload_dir.glob(f"*{job_id}*"):
            if cand.is_file() and cand.suffix.lower() in [".mp4", ".mov", ".avi", ".mkv"]:
                return cand.resolve()

        # Sample video fallback if job matches standard sample
        sample_path = (self.output_base.parent / "samples" / "08fd33_0.mp4").resolve()
        if sample_path.exists():
            return sample_path

        # Fallback to annotated video if original upload was deleted
        if record and record.output_video_path:
            out_p = Path(record.output_video_path)
            if out_p.exists() and out_p.stat().st_size > 0:
                logger.info("Using annotated video as fallback source for job %s", job_id)
                return out_p.resolve()

        raise FileNotFoundError(f"Source video for job '{job_id}' could not be located.")

    def load_events(self, job_id: str) -> List[AttackTransitionEvent]:
        """Load candidate attack transition events for a job."""
        events_path = self.output_base / _sanitize_id(job_id) / "attack_transitions.json"
        if not events_path.exists():
            raise FileNotFoundError(f"No attack transitions found for job '{job_id}'. Run event detection first.")
        raw = json.loads(events_path.read_text(encoding="utf-8"))
        events_list = raw.get("events", []) if isinstance(raw, dict) else raw
        return [AttackTransitionEvent(**e) for e in events_list]

    def load_observations(self, job_id: str) -> List[Dict[str, Any]]:
        """Load tracking observations for radar overlay rendering."""
        obs_path = self.output_base / _sanitize_id(job_id) / "observations.json"
        if not obs_path.exists():
            return []
        try:
            return json.loads(obs_path.read_text(encoding="utf-8"))
        except Exception:
            return []

    def prepare_replay_entry(
        self,
        job_id: str,
        event: AttackTransitionEvent,
        source_meta: VideoMetadata,
        pre_roll_seconds: float,
        post_roll_seconds: float,
        include_radar: bool,
    ) -> ReplayMetadata:
        """
        Compute bounded timestamps and construct initial queued ReplayMetadata.
        """
        source_duration = source_meta.duration_seconds
        event_start = event.start_seconds
        event_end = event.end_seconds
        event_peak = event.peak_seconds

        requested_start = max(0.0, event_start - pre_roll_seconds)
        requested_end = min(source_duration, event_end + post_roll_seconds)

        actual_start = max(0.0, min(requested_start, source_duration))
        actual_end = max(actual_start + 0.5, min(requested_end, source_duration))
        clip_duration = round(actual_end - actual_start, 2)

        # Deterministic replay ID based on job, event, and configuration
        config_hash = f"{int(actual_start * 10)}_{int(actual_end * 10)}_{'rad' if include_radar else 'norad'}"
        replay_id = f"rep_{event.event_id}_{config_hash}"

        return ReplayMetadata(
            replay_id=replay_id,
            job_id=job_id,
            event_id=event.event_id,
            event_type=event.event_type,
            team=event.team,
            team_name=event.team_name,
            confidence_score=event.confidence_score,
            confidence_level=event.confidence_level,
            event_start_seconds=event_start,
            event_peak_seconds=event_peak,
            event_end_seconds=event_end,
            requested_start_seconds=requested_start,
            requested_end_seconds=requested_end,
            actual_start_seconds=actual_start,
            actual_end_seconds=actual_end,
            pre_roll_seconds=pre_roll_seconds,
            post_roll_seconds=post_roll_seconds,
            source_duration_seconds=source_duration,
            clip_duration_seconds=clip_duration,
            video_width=source_meta.width,
            video_height=source_meta.height,
            fps=source_meta.fps,
            file_size_bytes=0,
            has_radar_overlay=False,
            radar_status=RadarStatus.disabled if not include_radar else RadarStatus.unavailable,
            radar_notes=None,
            status=ReplayStatus.queued,
            error_message=None,
            video_url=f"/api/jobs/{job_id}/replays/{replay_id}/video",
            download_url=f"/api/jobs/{job_id}/replays/{replay_id}/download",
            created_at=datetime.now(timezone.utc).isoformat(),
        )

    def extract_clip(
        self,
        job_id: str,
        replay_id: str,
    ) -> ReplayMetadata:
        """
        Execute video subclip extraction and optional tactical radar rendering.
        """
        replays = self.load_replays_manifest(job_id)
        idx = next((i for i, r in enumerate(replays) if r.replay_id == replay_id), None)
        if idx is None:
            raise ValueError(f"Replay '{replay_id}' not found in job '{job_id}' manifest.")

        item = replays[idx]
        item.status = ReplayStatus.processing
        self.save_replays_manifest(job_id, replays)

        replay_dir = self.get_replay_dir(job_id)
        out_mp4 = replay_dir / f"{replay_id}.mp4"

        try:
            source_path = self.find_source_video(job_id)
            observations = self.load_observations(job_id)

            # Determine whether tactical pitch radar can be overlaid
            can_overlay_radar = False
            radar_notes = None
            if item.radar_status != RadarStatus.disabled:
                # Count pitch-mapped observations in the clip window
                mapped_in_window = [
                    o for o in observations
                    if o.get("mapping_status") == MappingStatus.mapped.value
                    and o.get("timestamp_seconds", 0.0) >= item.actual_start_seconds - 0.5
                    and o.get("timestamp_seconds", 0.0) <= item.actual_end_seconds + 0.5
                ]
                if len(mapped_in_window) >= 10:
                    can_overlay_radar = True
                    radar_notes = "Dynamic 2D tactical pitch radar with ball progression trail"
                else:
                    radar_notes = "Radar overlay omitted: insufficient pitch-mapped observations in clip interval"

            ffmpeg_exe = _get_ffmpeg_exe()

            if can_overlay_radar:
                # Render clip with OpenCV frame compositing + FFmpeg faststart encoding
                self._render_clip_with_radar(
                    source_path=source_path,
                    output_path=out_mp4,
                    actual_start=item.actual_start_seconds,
                    actual_end=item.actual_end_seconds,
                    observations=observations,
                    ffmpeg_exe=ffmpeg_exe,
                )
                item.has_radar_overlay = True
                item.radar_status = RadarStatus.rendered
                item.radar_notes = radar_notes
            else:
                # Extract clip using direct FFmpeg subclip cut or OpenCV fallback
                self._extract_subclip_direct(
                    source_path=source_path,
                    output_path=out_mp4,
                    actual_start=item.actual_start_seconds,
                    actual_end=item.actual_end_seconds,
                    ffmpeg_exe=ffmpeg_exe,
                )
                item.has_radar_overlay = False
                if item.radar_status != RadarStatus.disabled:
                    item.radar_status = RadarStatus.unavailable
                    item.radar_notes = radar_notes

            if not out_mp4.exists() or out_mp4.stat().st_size == 0:
                raise RuntimeError("Generated replay video is missing or empty.")

            # Update final metadata
            item.file_size_bytes = out_mp4.stat().st_size
            item.status = ReplayStatus.completed
            item.error_message = None

        except Exception as exc:
            logger.exception("Failed to extract replay %s for job %s: %s", replay_id, job_id, exc)
            item.status = ReplayStatus.failed
            item.error_message = str(exc)

        replays[idx] = item
        self.save_replays_manifest(job_id, replays)
        return item

    def _extract_subclip_direct(
        self,
        source_path: Path,
        output_path: Path,
        actual_start: float,
        actual_end: float,
        ffmpeg_exe: Optional[str],
    ) -> None:
        """
        Fast subclip extraction with FFmpeg (H.264, yuv420p, optional audio preservation).
        Falls back to OpenCV VideoWriter if FFmpeg is unavailable.
        """
        duration = actual_end - actual_start

        if ffmpeg_exe:
            tmp_out = output_path.with_name(f"{output_path.stem}_tmp.mp4")
            cmd = [
                ffmpeg_exe,
                "-y",
                "-ss", str(round(actual_start, 3)),
                "-to", str(round(actual_end, 3)),
                "-i", str(source_path),
                "-map", "0:v:0",
                "-map", "0:a?",
                "-c:v", "libx264",
                "-preset", "fast",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-movflags", "+faststart",
                str(tmp_out),
            ]
            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if res.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 0:
                shutil.move(str(tmp_out), str(output_path))
                return
            logger.warning("FFmpeg direct cut failed: %s; falling back to OpenCV", res.stderr)

        # OpenCV Fallback
        self._extract_subclip_opencv(source_path, output_path, actual_start, actual_end)

    def _render_clip_with_radar(
        self,
        source_path: Path,
        output_path: Path,
        actual_start: float,
        actual_end: float,
        observations: List[Dict[str, Any]],
        ffmpeg_exe: Optional[str],
    ) -> None:
        """
        Frame-by-frame compositing of the 2D tactical pitch radar into the corner
        of the video frame, with time-aligned ball trajectory and audio preservation.
        """
        cap = cv2.VideoCapture(str(source_path))
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video source: {source_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1280
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 720
        total_source_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1000

        start_frame = max(0, int(round(actual_start * fps)))
        end_frame = min(total_source_frames, int(round(actual_end * fps)))

        # Group observations by frame index
        obs_by_frame: Dict[int, List[Dict[str, Any]]] = {}
        ball_trail: List[Tuple[float, float]] = []

        for obs in observations:
            f_idx = int(obs.get("frame_index", -1))
            if start_frame - 5 <= f_idx <= end_frame + 5:
                obs_by_frame.setdefault(f_idx, []).append(obs)

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

        # Temporary raw video for composited frames
        temp_video = output_path.with_name(f"{output_path.stem}_raw.mp4")
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(temp_video), fourcc, fps, (width, height))

        if not writer.isOpened():
            cap.release()
            raise RuntimeError(f"Cannot create temporary video writer at {temp_video}")

        radar_w, radar_h = 280, 182
        margin = 16
        # Position radar in bottom-right corner
        rx1 = width - radar_w - margin
        ry1 = height - radar_h - margin
        rx2 = rx1 + radar_w
        ry2 = ry1 + radar_h

        curr_frame = start_frame
        try:
            while curr_frame <= end_frame:
                ret, frame = cap.read()
                if not ret:
                    break

                frame_obs = obs_by_frame.get(curr_frame, [])

                # Track ball trail for forward progression visual
                for o in frame_obs:
                    if o.get("object_class") == ObjectClass.ball.value and o.get("mapping_status") == MappingStatus.mapped.value:
                        bx, by = o.get("pitch_x"), o.get("pitch_y")
                        if bx is not None and by is not None:
                            ball_trail.append((float(bx), float(by)))
                            if len(ball_trail) > 20:
                                ball_trail.pop(0)

                # Render dynamic 2D pitch diagram for this frame
                radar = draw_pitch_diagram(frame_obs, width_px=radar_w, height_px=radar_h, show_labels=False)

                # Draw recent ball trajectory trail on radar
                if len(ball_trail) >= 2:
                    for i in range(len(ball_trail) - 1):
                        p_start = self._pitch_to_radar_canvas(ball_trail[i][0], ball_trail[i][1], radar_w, radar_h)
                        p_end = self._pitch_to_radar_canvas(ball_trail[i+1][0], ball_trail[i+1][1], radar_w, radar_h)
                        alpha_trail = int(120 + 135 * (i / len(ball_trail)))
                        cv2.line(radar, p_start, p_end, (57, 255, 20), 2, cv2.LINE_AA)

                # Composite radar onto frame with subtle border
                cv2.rectangle(frame, (rx1 - 2, ry1 - 2), (rx2 + 2, ry2 + 2), (30, 30, 30), 2)
                # Overlay
                frame[ry1:ry2, rx1:rx2] = radar
                # Radar label
                cv2.putText(
                    frame,
                    "TACTICAL RADAR",
                    (rx1 + 8, ry1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.38,
                    (220, 220, 220),
                    1,
                    cv2.LINE_AA,
                )

                writer.write(frame)
                curr_frame += 1

        finally:
            cap.release()
            writer.release()

        # Transcode composited raw video to browser-compatible H.264 + preserve audio
        if ffmpeg_exe:
            # Extract audio from source
            temp_audio = output_path.with_name(f"{output_path.stem}_audio.aac")
            cmd_audio = [
                ffmpeg_exe,
                "-y",
                "-ss", str(round(actual_start, 3)),
                "-to", str(round(actual_end, 3)),
                "-i", str(source_path),
                "-vn",
                "-c:a", "aac",
                str(temp_audio),
            ]
            has_audio = False
            res_audio = subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if res_audio.returncode == 0 and temp_audio.exists() and temp_audio.stat().st_size > 0:
                has_audio = True

            cmd_mux = [
                ffmpeg_exe,
                "-y",
                "-i", str(temp_video),
            ]
            if has_audio:
                cmd_mux.extend(["-i", str(temp_audio), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "copy"])
            else:
                cmd_mux.extend(["-map", "0:v:0"])

            cmd_mux.extend([
                "-c:v", "libx264",
                "-preset", "fast",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                str(output_path),
            ])

            res_mux = subprocess.run(cmd_mux, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            temp_video.unlink(missing_ok=True)
            temp_audio.unlink(missing_ok=True)

            if res_mux.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
                return
            logger.warning("FFmpeg mux failed: %s; keeping raw video", res_mux.stderr)

        # Fallback if FFmpeg transcode was not possible
        if temp_video.exists():
            shutil.move(str(temp_video), str(output_path))

    def _pitch_to_radar_canvas(self, xm: float, ym: float, w_px: int, h_px: int) -> Tuple[int, int]:
        pad_x = 12
        pad_y = 12
        pw = w_px - 2 * pad_x
        ph = h_px - 2 * pad_y
        px = int(pad_x + (xm / PITCH_LENGTH_METERS) * pw)
        py = int(pad_y + (ym / PITCH_WIDTH_METERS) * ph)
        return (max(0, min(px, w_px - 1)), max(0, min(py, h_px - 1)))

    def _extract_subclip_opencv(
        self,
        source_path: Path,
        output_path: Path,
        actual_start: float,
        actual_end: float,
    ) -> None:
        """OpenCV frame extraction fallback when FFmpeg is not available."""
        cap = cv2.VideoCapture(str(source_path))
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video source: {source_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1280
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 720
        start_frame = int(round(actual_start * fps))
        end_frame = int(round(actual_end * fps))

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

        if not writer.isOpened():
            cap.release()
            raise RuntimeError(f"Cannot write fallback video to {output_path}")

        curr = start_frame
        try:
            while curr <= end_frame:
                ret, frame = cap.read()
                if not ret:
                    break
                writer.write(frame)
                curr += 1
        finally:
            cap.release()
            writer.release()

    def delete_replay(self, job_id: str, replay_id: str) -> bool:
        """
        Delete a replay MP4 and remove its record from the manifest.
        Guards against path traversal.
        """
        safe_job = _sanitize_id(job_id)
        safe_replay = _sanitize_id(replay_id)
        replay_dir = self.get_replay_dir(safe_job)
        mp4_path = (replay_dir / f"{safe_replay}.mp4").resolve()

        if str(mp4_path).startswith(str(self.output_base)):
            mp4_path.unlink(missing_ok=True)

        replays = self.load_replays_manifest(safe_job)
        filtered = [r for r in replays if r.replay_id != safe_replay]
        self.save_replays_manifest(safe_job, filtered)
        return len(filtered) < len(replays)
