"""
Football player and ball detection using Roboflow Sports YOLO weights.

Models used (football-specific, NOT generic COCO):
  - football-player-detection.pt  — classes: ball(0), goalkeeper(1), player(2), referee(3)
  - football-ball-detection.pt    — class: ball(0)

Weights are downloaded once to MODELS_DIR if not already present.
The ball model runs at full resolution to maximise detection of the small ball;
the player model is run at INFERENCE_WIDTH.

License: Roboflow Sports weights are released under CC BY 4.0.
         https://github.com/roboflow/sports
"""
from __future__ import annotations

import logging
import urllib.request
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

# Class IDs in football-player-detection.pt
BALL_CLASS_ID = 0
GOALKEEPER_CLASS_ID = 1
PLAYER_CLASS_ID = 2
REFEREE_CLASS_ID = 3


def _download_model(url: str, dest: Path) -> None:
    """Check if model exists; if not, raise FileNotFoundError with instructions."""
    if dest.exists() and dest.stat().st_size > 10_000:
        logger.info("Model already cached: %s (%.1f MB)", dest.name, dest.stat().st_size / 1e6)
        return
    raise FileNotFoundError(
        f"Pretrained football model weights not found at '{dest}'. "
        f"Please run 'python scripts/download_models.py' from the repository root to fetch them."
    )



def _get_device() -> str:
    """Return 'cuda' if a CUDA GPU is available, else 'cpu'."""
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


class FootballDetector:
    """
    Wraps the two Roboflow Sports YOLO models.

    Player model: detects players, goalkeepers, referees, and ball.
    Ball model:   dedicated high-sensitivity ball detector.

    Detections from both models are merged; when a ball is found by the
    dedicated model but not the player model, that detection wins.
    """

    def __init__(
        self,
        models_dir: Path,
        player_model_url: str,
        ball_model_url: str,
        conf_threshold: float = 0.3,
        device: Optional[str] = None,
    ) -> None:
        from ultralytics import YOLO  # imported lazily to allow mocking in tests

        self.conf = conf_threshold
        self.device = device or _get_device()

        player_pt = models_dir / "football-player-detection.pt"
        ball_pt   = models_dir / "football-ball-detection.pt"

        _download_model(player_model_url, player_pt)
        _download_model(ball_model_url, ball_pt)

        logger.info("Loading player model on %s …", self.device)
        self.player_model = YOLO(str(player_pt))
        self.player_model.to(self.device)

        logger.info("Loading ball model on %s …", self.device)
        self.ball_model = YOLO(str(ball_pt))
        self.ball_model.to(self.device)

        logger.info("FootballDetector ready (device=%s)", self.device)

    def detect(self, frame_bgr: np.ndarray) -> "DetectionResult":
        """
        Run both models on a single BGR frame.

        Returns:
            DetectionResult with separate supervision Detections for players
            (including goalkeeper/referee) and ball.
        """
        import supervision as sv

        # --- Player model (players, goalkeepers, referees, ball) ---------------
        p_results = self.player_model.predict(
            frame_bgr,
            conf=self.conf,
            verbose=False,
            device=self.device,
        )[0]
        all_player_dets = sv.Detections.from_ultralytics(p_results)

        # Separate ball detections from player-model
        ball_mask_p = all_player_dets.class_id == BALL_CLASS_ID
        players_dets = all_player_dets[~ball_mask_p]
        ball_from_player = all_player_dets[ball_mask_p]

        # --- Dedicated ball model ----------------------------------------------
        b_results = self.ball_model.predict(
            frame_bgr,
            conf=self.conf,
            verbose=False,
            device=self.device,
        )[0]
        ball_dets_raw = sv.Detections.from_ultralytics(b_results)
        # The ball model may have a different class_id scheme; take all detections
        # and remap class_id to BALL_CLASS_ID for consistency.
        if len(ball_dets_raw) > 0:
            ball_dets_raw.class_id[:] = BALL_CLASS_ID

        # --- Merge ball detections: prefer dedicated ball model with size & aspect validation
        candidates = ball_dets_raw if len(ball_dets_raw) > 0 else ball_from_player
        valid_indices = []

        if len(candidates) > 0:
            for idx in range(len(candidates)):
                bx1, by1, bx2, by2 = candidates.xyxy[idx]
                bw = bx2 - bx1
                bh = by2 - by1
                bconf = float(candidates.confidence[idx]) if candidates.confidence is not None else 0.0

                # Reject tiny noise (< 3px) or massive non-ball objects (> 55px on 1280w frame)
                if bw < 3.0 or bh < 3.0 or bw > 55.0 or bh > 55.0:
                    continue

                # Aspect ratio check: football is roughly square in 2D projection
                aspect = bw / max(bh, 1e-4)
                if not (0.55 <= aspect <= 1.85):
                    continue

                # Minimum calibrated confidence
                if bconf < 0.25:
                    continue

                valid_indices.append(idx)

            if valid_indices:
                filtered_candidates = candidates[np.array(valid_indices)]
                # If multiple valid candidates, take the highest confidence ball detection
                if len(filtered_candidates) > 1 and filtered_candidates.confidence is not None:
                    best_idx = int(np.argmax(filtered_candidates.confidence))
                    ball_dets = filtered_candidates[[best_idx]]
                else:
                    ball_dets = filtered_candidates
            else:
                ball_dets = sv.Detections.empty()
                ball_dets.class_id = np.array([], dtype=int)
        else:
            ball_dets = sv.Detections.empty()
            ball_dets.class_id = np.array([], dtype=int)

        return DetectionResult(players=players_dets, ball=ball_dets)


class DetectionResult:
    """Container for per-frame detection results."""

    def __init__(self, players: "sv.Detections", ball: "sv.Detections") -> None:
        self.players = players  # may contain PLAYER, GOALKEEPER, REFEREE
        self.ball = ball        # may be empty — never fabricate

    @property
    def ball_detected(self) -> bool:
        return len(self.ball) > 0

    def player_mask(self, class_id: int) -> "sv.Detections":
        """Return only detections with a specific class_id."""
        mask = self.players.class_id == class_id
        return self.players[mask]
