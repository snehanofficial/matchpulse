#!/usr/bin/env python3
"""
MatchPulse Pitch Calibration & Diagnostic Tool.

Provides both automated (YOLO keypoint model) and manual (4+ correspondence) calibration,
generating diagnostic visual artifacts:
1. landmarks_overlay.jpg: Frame with annotated pitch keypoints and coordinates.
2. pitch_radar.png: 2D top-down tactical pitch diagram (105m x 68m) with mapped player anchors & ball.
3. pitch_calibration.json: Reusable calibration file for the camera viewpoint.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import cv2
import numpy as np

# Ensure backend app is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.schemas.tracking import BoundingBox, ObjectClass
from app.services.detector import FootballDetector
from app.services.pitch_detector import CANONICAL_PITCH_LANDMARKS, PitchDetector
from app.services.pitch_mapper import (
    PITCH_LENGTH_METERS,
    PITCH_WIDTH_METERS,
    PitchMapper,
    compute_anchor,
    draw_pitch_diagram,
)
from app.services.video_io import validate_and_get_metadata

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("calibrate_pitch")


def parse_args():
    parser = argparse.ArgumentParser(description="MatchPulse Pitch Calibration & Diagnostics")
    parser.add_argument(
        "--video",
        type=Path,
        default=Path("data/samples/08fd33_0.mp4"),
        help="Path to input football match video",
    )
    parser.add_argument(
        "--frame-idx",
        type=int,
        default=250,
        help="Frame index to calibrate and visualize on",
    )
    parser.add_argument(
        "--calibration-json",
        type=Path,
        default=None,
        help="Path to manual calibration JSON file (optional)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/outputs/calibration_diagnostics"),
        help="Directory to save diagnostic outputs",
    )
    return parser.parse_args()


def extract_frame(video_path: Path, frame_idx: int) -> np.ndarray:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file: {video_path}")
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ret, frame = cap.read()
    cap.release()
    if not ret or frame is None:
        raise RuntimeError(f"Could not read frame {frame_idx} from {video_path}")
    return frame


def draw_detected_landmarks(frame: np.ndarray, detected_kpts: list) -> np.ndarray:
    annotated = frame.copy()
    for idx, px, py, conf in detected_kpts:
        ix, iy = int(round(px)), int(round(py))
        # Draw prominent keypoint marker
        cv2.circle(annotated, (ix, iy), 6, (0, 255, 255), -1)
        cv2.circle(annotated, (ix, iy), 8, (0, 0, 0), 2)

        name = CANONICAL_PITCH_LANDMARKS.get(idx, (0, 0, f"KPT_{idx}"))[2]
        pitch_coord = CANONICAL_PITCH_LANDMARKS.get(idx, (0, 0, ""))[0:2]
        label = f"#{idx} ({pitch_coord[0]:.1f}m, {pitch_coord[1]:.1f}m)"

        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        cv2.rectangle(annotated, (ix + 6, iy - th - 4), (ix + tw + 10, iy + 4), (0, 0, 0), -1)
        cv2.putText(
            annotated,
            label,
            (ix + 8, iy - 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (0, 255, 255),
            1,
            cv2.LINE_AA,
        )
    return annotated


def main():
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    print("==================================================================")
    print("MatchPulse — Phase 2: Pitch Calibration & Diagnostics")
    print(f"Video: {args.video} (Target Frame: {args.frame_idx})")
    print("==================================================================")

    # 1. Extract frame
    meta = validate_and_get_metadata(args.video)
    print(f"✓ Video metadata: {meta.width}x{meta.height} @ {meta.fps:.1f} fps, {meta.frame_count} frames")
    frame = extract_frame(args.video, args.frame_idx)

    # Resize to inference width if configured
    if settings.INFERENCE_WIDTH and settings.INFERENCE_WIDTH != meta.width:
        scale = settings.INFERENCE_WIDTH / meta.width
        new_h = int(meta.height * scale)
        frame = cv2.resize(frame, (settings.INFERENCE_WIDTH, new_h))
        print(f"✓ Frame resized to {settings.INFERENCE_WIDTH}x{new_h} for inference")

    # 2. Calibration (Manual vs Automated)
    detected_kpts = []
    if args.calibration_json and args.calibration_json.exists():
        print(f"→ Using manual calibration from: {args.calibration_json}")
        mapper = PitchMapper.load_json(args.calibration_json)
    else:
        print("→ Running automated pitch landmark detection (football-pitch-detection.pt) …")
        detector = PitchDetector(settings.PITCH_MODEL_PATH)
        detected_kpts = detector.detect_keypoints(frame, conf_threshold=0.45)
        print(f"✓ Detected {len(detected_kpts)} pitch landmarks with conf >= 0.45")
        for kpt_idx, px, py, conf in detected_kpts:
            name = CANONICAL_PITCH_LANDMARKS.get(kpt_idx, (0, 0, f"KPT_{kpt_idx}"))[2]
            print(f"   Landmark #{kpt_idx:02d} ({name}): pixel=({px:6.1f}, {py:6.1f}) conf={conf:.2f}")

        mapper = detector.calibrate_frame(frame, conf_threshold=0.45)

    if not mapper.is_valid:
        print(f"✗ Calibration failed: {mapper.error_message}")
        sys.exit(1)

    print(f"✓ Homography matrix estimated successfully!")
    print(f"✓ Mean reprojection error: {mapper.reprojection_error:.2f} meters")

    # 3. Save calibration JSON
    cal_file = args.output_dir / "pitch_calibration.json"
    mapper.save_json(cal_file)
    print(f"✓ Saved calibration file: {cal_file}")

    # 4. Generate landmarks overlay image
    if detected_kpts:
        overlay = draw_detected_landmarks(frame, detected_kpts)
    else:
        overlay = frame.copy()
    overlay_path = args.output_dir / "landmarks_overlay.jpg"
    cv2.imwrite(str(overlay_path), overlay)
    print(f"✓ Saved landmarks overlay: {overlay_path}")

    # 5. Detect players and ball on this frame to test ground mapping
    print("→ Running player and ball detector on calibration frame …")
    foot_detector = FootballDetector(
        models_dir=settings.MODELS_DIR,
        player_model_url=settings.PLAYER_MODEL_URL,
        ball_model_url=settings.BALL_MODEL_URL,
        conf_threshold=settings.DETECTION_CONF,
    )
    res = foot_detector.detect(frame)

    # Map player anchors
    mapped_obs = []
    total_objects = 0
    mapped_objects = 0

    for i in range(len(res.players)):
        total_objects += 1
        x1, y1, x2, y2 = res.players.xyxy[i].astype(float)
        bbox = BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2)
        ax, ay = compute_anchor(bbox, ObjectClass.player)
        xm, ym, xn, yn, status = mapper.pixel_to_pitch(ax, ay)
        if status.value == "mapped":
            mapped_objects += 1
        mapped_obs.append({
            "object_class": "player",
            "team": "team_a" if i % 2 == 0 else "team_b",
            "track_id": i + 1,
            "pitch_x": xm,
            "pitch_y": ym,
            "x_normalized": xn,
            "y_normalized": yn,
            "mapping_status": status.value,
        })

    # Ball
    if len(res.ball) > 0:
        total_objects += 1
        bx1, by1, bx2, by2 = res.ball.xyxy[0].astype(float)
        bbox = BoundingBox(x1=bx1, y1=by1, x2=bx2, y2=by2)
        ax, ay = compute_anchor(bbox, ObjectClass.ball)
        xm, ym, xn, yn, status = mapper.pixel_to_pitch(ax, ay)
        if status.value == "mapped":
            mapped_objects += 1
        mapped_obs.append({
            "object_class": "ball",
            "team": "unknown",
            "track_id": None,
            "pitch_x": xm,
            "pitch_y": ym,
            "x_normalized": xn,
            "y_normalized": yn,
            "mapping_status": status.value,
        })

    coverage = (mapped_objects / total_objects * 100.0) if total_objects > 0 else 0.0
    print(f"✓ Mapped {mapped_objects}/{total_objects} detected objects onto 105m x 68m pitch ({coverage:.1f}% coverage)")

    # 6. Render 2D Top-Down Tactical Pitch Radar
    radar = draw_pitch_diagram(mapped_obs, width_px=840, height_px=544)
    radar_path = args.output_dir / "pitch_radar.png"
    cv2.imwrite(str(radar_path), radar)
    print(f"✓ Saved top-down 2D tactical pitch radar: {radar_path}")

    print("==================================================================")
    print("CALIBRATION DIAGNOSTICS SUMMARY:")
    print(f"  - Reprojection Error: {mapper.reprojection_error:.2f} m")
    print(f"  - Mapping Coverage:   {coverage:.1f}% ({mapped_objects}/{total_objects} objects)")
    print(f"  - Canonical System:   X in [0.0, {PITCH_LENGTH_METERS}m], Y in [0.0, {PITCH_WIDTH_METERS}m]")
    print(f"  - Output Artifacts:   {args.output_dir}/")
    print("==================================================================")


if __name__ == "__main__":
    main()
