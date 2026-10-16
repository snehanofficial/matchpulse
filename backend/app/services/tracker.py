"""
Player tracking using supervision's ByteTrack.

ByteTrack is chosen because:
  - It is included with supervision (no extra install).
  - It is computationally lightweight — important on a 6 GB VRAM laptop GPU.
  - It maintains persistent track IDs across frames via Kalman prediction.

The tracker is applied only to player/goalkeeper/referee detections.
Ball detections are NOT tracked by ID because the ball is too small and fast
for reliable re-identification with ByteTrack; instead we report ball position
per-frame when available.
"""
from __future__ import annotations

import logging
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)


class PlayerTracker:
    """
    Thin wrapper around supervision ByteTrack.
    """

    def __init__(
        self,
        fps: float = 25.0,
        track_activation_threshold: float = 0.25,
        lost_track_buffer: int = 45,
        minimum_matching_threshold: float = 0.8,
        frame_rate: Optional[int] = None,
        minimum_consecutive_frames: int = 2,
    ) -> None:
        import supervision as sv

        self._tracker = sv.ByteTrack(
            track_activation_threshold=track_activation_threshold,
            lost_track_buffer=lost_track_buffer,
            minimum_matching_threshold=minimum_matching_threshold,
            frame_rate=frame_rate or int(fps),
            minimum_consecutive_frames=minimum_consecutive_frames,
        )
        logger.info(
            "PlayerTracker initialised (ByteTrack, fps=%.1f, min_consecutive=%d, lost_buffer=%d)",
            fps,
            minimum_consecutive_frames,
            lost_track_buffer,
        )

    def update(self, detections: "sv.Detections") -> "sv.Detections":
        """
        Update tracker with new detections.

        Returns detections augmented with .tracker_id (numpy int array).
        If input is empty, returns empty detections (no crash).
        """
        import supervision as sv

        if len(detections) == 0:
            return detections
        return self._tracker.update_with_detections(detections)

    def reset(self) -> None:
        """Reset tracker state (call between videos)."""
        self._tracker.reset()
