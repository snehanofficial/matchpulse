"""
Football pitch landmark detection and automated camera calibration.

Uses the Roboflow Sports 32-keypoint pose estimation model (football-pitch-detection.pt)
to detect field markings, intersections, and circles, mapping them to canonical
105m x 68m pitch coordinates.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.schemas.tracking import CalibrationPoint
from app.services.pitch_mapper import (
    PITCH_LENGTH_METERS,
    PITCH_WIDTH_METERS,
    PitchMapper,
)

logger = logging.getLogger(__name__)

# Canonical FIFA pitch dimensions (in meters)
CANONICAL_PITCH_LENGTH: float = 105.0
CANONICAL_PITCH_WIDTH: float = 68.0

# Official FIFA regulation marking dimensions (in meters)
_PENALTY_BOX_WIDTH_M = 40.32
_PENALTY_BOX_LENGTH_M = 16.50
_GOAL_BOX_WIDTH_M = 18.32
_GOAL_BOX_LENGTH_M = 5.50
_CENTER_CIRCLE_RADIUS_M = 9.15
_PENALTY_SPOT_DIST_M = 11.00

# Canonical 32 Keypoints mapped into meters on a 105.0m x 68.0m regulation football pitch
# Origin (0.0, 0.0) is the top-left corner flag (touchline/goal-line intersection)
CANONICAL_PITCH_LANDMARKS: Dict[int, Tuple[float, float, str]] = {
    0: (0.0, 0.0, "TOP_LEFT_CORNER"),
    1: (0.0, (CANONICAL_PITCH_WIDTH - _PENALTY_BOX_WIDTH_M) / 2.0, "LEFT_GOAL_LINE_PENALTY_BOX_TOP"),
    2: (0.0, (CANONICAL_PITCH_WIDTH - _GOAL_BOX_WIDTH_M) / 2.0, "LEFT_GOAL_LINE_GOAL_BOX_TOP"),
    3: (0.0, (CANONICAL_PITCH_WIDTH + _GOAL_BOX_WIDTH_M) / 2.0, "LEFT_GOAL_LINE_GOAL_BOX_BOTTOM"),
    4: (0.0, (CANONICAL_PITCH_WIDTH + _PENALTY_BOX_WIDTH_M) / 2.0, "LEFT_GOAL_LINE_PENALTY_BOX_BOTTOM"),
    5: (0.0, CANONICAL_PITCH_WIDTH, "BOTTOM_LEFT_CORNER"),
    6: (_GOAL_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH - _GOAL_BOX_WIDTH_M) / 2.0, "LEFT_GOAL_BOX_CORNER_TOP"),
    7: (_GOAL_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH + _GOAL_BOX_WIDTH_M) / 2.0, "LEFT_GOAL_BOX_CORNER_BOTTOM"),
    8: (_PENALTY_SPOT_DIST_M, CANONICAL_PITCH_WIDTH / 2.0, "LEFT_PENALTY_SPOT"),
    9: (_PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH - _PENALTY_BOX_WIDTH_M) / 2.0, "LEFT_PENALTY_BOX_CORNER_TOP"),
    10: (_PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH - _GOAL_BOX_WIDTH_M) / 2.0, "LEFT_PENALTY_BOX_GOAL_WIDTH_TOP"),
    11: (_PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH + _GOAL_BOX_WIDTH_M) / 2.0, "LEFT_PENALTY_BOX_GOAL_WIDTH_BOTTOM"),
    12: (_PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH + _PENALTY_BOX_WIDTH_M) / 2.0, "LEFT_PENALTY_BOX_CORNER_BOTTOM"),
    13: (CANONICAL_PITCH_LENGTH / 2.0, 0.0, "HALFWAY_LINE_TOP_TOUCHLINE"),
    14: (CANONICAL_PITCH_LENGTH / 2.0, CANONICAL_PITCH_WIDTH / 2.0 - _CENTER_CIRCLE_RADIUS_M, "CENTER_CIRCLE_TOP"),
    15: (CANONICAL_PITCH_LENGTH / 2.0, CANONICAL_PITCH_WIDTH / 2.0 + _CENTER_CIRCLE_RADIUS_M, "CENTER_CIRCLE_BOTTOM"),
    16: (CANONICAL_PITCH_LENGTH / 2.0, CANONICAL_PITCH_WIDTH, "HALFWAY_LINE_BOTTOM_TOUCHLINE"),
    17: (CANONICAL_PITCH_LENGTH - _PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH - _PENALTY_BOX_WIDTH_M) / 2.0, "RIGHT_PENALTY_BOX_CORNER_TOP"),
    18: (CANONICAL_PITCH_LENGTH - _PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH - _GOAL_BOX_WIDTH_M) / 2.0, "RIGHT_PENALTY_BOX_GOAL_WIDTH_TOP"),
    19: (CANONICAL_PITCH_LENGTH - _PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH + _GOAL_BOX_WIDTH_M) / 2.0, "RIGHT_PENALTY_BOX_GOAL_WIDTH_BOTTOM"),
    20: (CANONICAL_PITCH_LENGTH - _PENALTY_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH + _PENALTY_BOX_WIDTH_M) / 2.0, "RIGHT_PENALTY_BOX_CORNER_BOTTOM"),
    21: (CANONICAL_PITCH_LENGTH - _PENALTY_SPOT_DIST_M, CANONICAL_PITCH_WIDTH / 2.0, "RIGHT_PENALTY_SPOT"),
    22: (CANONICAL_PITCH_LENGTH - _GOAL_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH - _GOAL_BOX_WIDTH_M) / 2.0, "RIGHT_GOAL_BOX_CORNER_TOP"),
    23: (CANONICAL_PITCH_LENGTH - _GOAL_BOX_LENGTH_M, (CANONICAL_PITCH_WIDTH + _GOAL_BOX_WIDTH_M) / 2.0, "RIGHT_GOAL_BOX_CORNER_BOTTOM"),
    24: (CANONICAL_PITCH_LENGTH, 0.0, "TOP_RIGHT_CORNER"),
    25: (CANONICAL_PITCH_LENGTH, (CANONICAL_PITCH_WIDTH - _PENALTY_BOX_WIDTH_M) / 2.0, "RIGHT_GOAL_LINE_PENALTY_BOX_TOP"),
    26: (CANONICAL_PITCH_LENGTH, (CANONICAL_PITCH_WIDTH - _GOAL_BOX_WIDTH_M) / 2.0, "RIGHT_GOAL_LINE_GOAL_BOX_TOP"),
    27: (CANONICAL_PITCH_LENGTH, (CANONICAL_PITCH_WIDTH + _GOAL_BOX_WIDTH_M) / 2.0, "RIGHT_GOAL_LINE_GOAL_BOX_BOTTOM"),
    28: (CANONICAL_PITCH_LENGTH, (CANONICAL_PITCH_WIDTH + _PENALTY_BOX_WIDTH_M) / 2.0, "RIGHT_GOAL_LINE_PENALTY_BOX_BOTTOM"),
    29: (CANONICAL_PITCH_LENGTH, CANONICAL_PITCH_WIDTH, "BOTTOM_RIGHT_CORNER"),
    30: (CANONICAL_PITCH_LENGTH / 2.0 - _CENTER_CIRCLE_RADIUS_M, CANONICAL_PITCH_WIDTH / 2.0, "CENTER_CIRCLE_LEFT"),
    31: (CANONICAL_PITCH_LENGTH / 2.0 + _CENTER_CIRCLE_RADIUS_M, CANONICAL_PITCH_WIDTH / 2.0, "CENTER_CIRCLE_RIGHT"),
}


class PitchDetector:
    """
    Detects keypoints on a football pitch and computes automated calibration.
    """

    def __init__(
        self,
        model_path: Optional[Path] = None,
        conf_threshold: float = 0.5,
        device: Optional[str] = None,
    ) -> None:
        self.conf_threshold = conf_threshold
        self.device = device or ("cuda" if self._has_cuda() else "cpu")
        self.model = None

        if model_path is not None and model_path.exists():
            from ultralytics import YOLO
            logger.info("Loading PitchDetector model from %s on %s …", model_path, self.device)
            self.model = YOLO(str(model_path))
            self.model.to(self.device)

    @staticmethod
    def _has_cuda() -> bool:
        try:
            import torch
            return torch.cuda.is_available()
        except ImportError:
            return False

    def detect_keypoints(
        self,
        frame_bgr: np.ndarray,
        conf_threshold: Optional[float] = None,
    ) -> List[Tuple[int, float, float, float]]:
        """
        Detect keypoints in a single frame.

        Returns:
            List of (keypoint_index, pixel_x, pixel_y, confidence)
        """
        if self.model is None:
            return []

        th = conf_threshold if conf_threshold is not None else self.conf_threshold
        results = self.model(frame_bgr, conf=0.25, verbose=False)

        detected: List[Tuple[int, float, float, float]] = []
        for r in results:
            if r.keypoints is None or len(r.keypoints.xy) == 0:
                continue
            xy = r.keypoints.xy[0].cpu().numpy()
            conf = r.keypoints.conf[0].cpu().numpy() if r.keypoints.conf is not None else None

            for idx in range(len(xy)):
                c = float(conf[idx]) if conf is not None else 1.0
                px, py = float(xy[idx, 0]), float(xy[idx, 1])
                # Filter out points with low confidence or invalid (0, 0) coordinates
                if c >= th and px > 2.0 and py > 2.0:
                    detected.append((idx, px, py, c))

        return detected

    def calibrate_frame(
        self,
        frame_bgr: np.ndarray,
        conf_threshold: Optional[float] = None,
        max_reproj_error: float = 8.0,
    ) -> PitchMapper:
        """
        Perform automated pitch calibration on a single frame by detecting landmarks
        and estimating homography to canonical 105m x 68m pitch coordinates.
        """
        detected = self.detect_keypoints(frame_bgr, conf_threshold=conf_threshold)
        if len(detected) < 4:
            mapper = PitchMapper()
            mapper.is_valid = False
            mapper.error_message = f"Insufficient keypoints detected: {len(detected)} (minimum 4 required)."
            return mapper

        correspondences: List[CalibrationPoint] = []
        for idx, px, py, conf in detected:
            if idx in CANONICAL_PITCH_LANDMARKS:
                pitch_x, pitch_y, name = CANONICAL_PITCH_LANDMARKS[idx]
                correspondences.append(
                    CalibrationPoint(
                        pixel_x=px,
                        pixel_y=py,
                        pitch_x=pitch_x,
                        pitch_y=pitch_y,
                        name=f"{name}_conf{conf:.2f}",
                    )
                )

        return PitchMapper.from_correspondences(
            correspondences,
            max_reproj_error=max_reproj_error,
        )
