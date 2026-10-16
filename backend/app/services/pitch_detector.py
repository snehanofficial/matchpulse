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

# Template geometry from Roboflow SoccerPitchConfiguration (in cm)
_TEMPLATE_LENGTH_CM = 12000.0
_TEMPLATE_WIDTH_CM = 7000.0
_PENALTY_BOX_WIDTH_CM = 4100.0
_PENALTY_BOX_LENGTH_CM = 2015.0
_GOAL_BOX_WIDTH_CM = 1832.0
_GOAL_BOX_LENGTH_CM = 550.0
_CENTER_CIRCLE_RADIUS_CM = 915.0
_PENALTY_SPOT_DIST_CM = 1100.0

# 32 Keypoint definition in cm (0-indexed matching model outputs)
_RAW_VERTICES_CM = [
    (0.0, 0.0),  # 0: Top-left pitch corner
    (0.0, (_TEMPLATE_WIDTH_CM - _PENALTY_BOX_WIDTH_CM) / 2.0),  # 1
    (0.0, (_TEMPLATE_WIDTH_CM - _GOAL_BOX_WIDTH_CM) / 2.0),     # 2
    (0.0, (_TEMPLATE_WIDTH_CM + _GOAL_BOX_WIDTH_CM) / 2.0),     # 3
    (0.0, (_TEMPLATE_WIDTH_CM + _PENALTY_BOX_WIDTH_CM) / 2.0),  # 4
    (0.0, _TEMPLATE_WIDTH_CM),  # 5: Bottom-left pitch corner
    (_GOAL_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _GOAL_BOX_WIDTH_CM) / 2.0),  # 6
    (_GOAL_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _GOAL_BOX_WIDTH_CM) / 2.0),  # 7
    (_PENALTY_SPOT_DIST_CM, _TEMPLATE_WIDTH_CM / 2.0),  # 8: Left penalty spot
    (_PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _PENALTY_BOX_WIDTH_CM) / 2.0),  # 9
    (_PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _GOAL_BOX_WIDTH_CM) / 2.0),     # 10
    (_PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _GOAL_BOX_WIDTH_CM) / 2.0),     # 11
    (_PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _PENALTY_BOX_WIDTH_CM) / 2.0),  # 12
    (_TEMPLATE_LENGTH_CM / 2.0, 0.0),  # 13: Halfway line top touchline
    (_TEMPLATE_LENGTH_CM / 2.0, _TEMPLATE_WIDTH_CM / 2.0 - _CENTER_CIRCLE_RADIUS_CM),  # 14: Center circle top
    (_TEMPLATE_LENGTH_CM / 2.0, _TEMPLATE_WIDTH_CM / 2.0 + _CENTER_CIRCLE_RADIUS_CM),  # 15: Center circle bottom
    (_TEMPLATE_LENGTH_CM / 2.0, _TEMPLATE_WIDTH_CM),  # 16: Halfway line bottom touchline
    (_TEMPLATE_LENGTH_CM - _PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _PENALTY_BOX_WIDTH_CM) / 2.0),  # 17
    (_TEMPLATE_LENGTH_CM - _PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _GOAL_BOX_WIDTH_CM) / 2.0),     # 18
    (_TEMPLATE_LENGTH_CM - _PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _GOAL_BOX_WIDTH_CM) / 2.0),     # 19
    (_TEMPLATE_LENGTH_CM - _PENALTY_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _PENALTY_BOX_WIDTH_CM) / 2.0),  # 20
    (_TEMPLATE_LENGTH_CM - _PENALTY_SPOT_DIST_CM, _TEMPLATE_WIDTH_CM / 2.0),  # 21: Right penalty spot
    (_TEMPLATE_LENGTH_CM - _GOAL_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _GOAL_BOX_WIDTH_CM) / 2.0),  # 22
    (_TEMPLATE_LENGTH_CM - _GOAL_BOX_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _GOAL_BOX_WIDTH_CM) / 2.0),  # 23
    (_TEMPLATE_LENGTH_CM, 0.0),  # 24: Top-right pitch corner
    (_TEMPLATE_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _PENALTY_BOX_WIDTH_CM) / 2.0),  # 25
    (_TEMPLATE_LENGTH_CM, (_TEMPLATE_WIDTH_CM - _GOAL_BOX_WIDTH_CM) / 2.0),     # 26
    (_TEMPLATE_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _GOAL_BOX_WIDTH_CM) / 2.0),     # 27
    (_TEMPLATE_LENGTH_CM, (_TEMPLATE_WIDTH_CM + _PENALTY_BOX_WIDTH_CM) / 2.0),  # 28
    (_TEMPLATE_LENGTH_CM, _TEMPLATE_WIDTH_CM),  # 29: Bottom-right pitch corner
    (_TEMPLATE_LENGTH_CM / 2.0 - _CENTER_CIRCLE_RADIUS_CM, _TEMPLATE_WIDTH_CM / 2.0),  # 30: Center circle left edge
    (_TEMPLATE_LENGTH_CM / 2.0 + _CENTER_CIRCLE_RADIUS_CM, _TEMPLATE_WIDTH_CM / 2.0),  # 31: Center circle right edge
]

# Canonical landmarks mapped into meters [105.0m x 68.0m]
CANONICAL_PITCH_LANDMARKS: Dict[int, Tuple[float, float, str]] = {
    idx: (
        round((x / _TEMPLATE_LENGTH_CM) * PITCH_LENGTH_METERS, 2),
        round((y / _TEMPLATE_WIDTH_CM) * PITCH_WIDTH_METERS, 2),
        f"KPT_{idx}",
    )
    for idx, (x, y) in enumerate(_RAW_VERTICES_CM)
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
