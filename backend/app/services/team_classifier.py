"""
Jersey-colour-based team classification.

Approach:
  1. Collect player bounding-box crops from multiple frames during a short
     warm-up pass (configurable; default = first 2 seconds).
  2. Compute the median HSV histogram of the torso region (top half of crop)
     for each crop.
  3. Run KMeans(n_clusters=2) to cluster into two groups.
  4. Assign team_a / team_b labels based on cluster centroids.
  5. For each new frame, assign each player crop to the nearest cluster.

This is deliberately simple and lightweight — no large vision model required.
It relies on jersey colour contrast, which is a reasonable assumption for
broadcast footage.  Goalkeepers are classified separately using the nearest
team centroid because they typically wear a different colour.

Limitations:
  - Fails if both teams wear very similar colours.
  - May swap team labels between clips.
  - Fully unknown classification is preserved when fewer than TEAM_MIN_CROPS
    samples are available.
"""
from __future__ import annotations

import logging
from typing import List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Number of histogram bins per HSV channel
_H_BINS = 16
_S_BINS = 8


def _extract_torso_feature(crop_bgr: np.ndarray) -> Optional[np.ndarray]:
    """
    Return a flattened HSV histogram for the top half (torso) of the crop.
    Returns None if the crop is too small to be meaningful.
    """
    h, w = crop_bgr.shape[:2]
    if h < 20 or w < 10:
        return None

    torso = crop_bgr[: h // 2, :]  # top half = jersey
    hsv = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)

    hist = cv2.calcHist(
        [hsv], [0, 1], None, [_H_BINS, _S_BINS], [0, 180, 0, 256]
    )
    cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
    return hist.flatten()


class TeamClassifier:
    """
    Two-team colour classifier.  Must call `fit(crops)` before `predict(crop)`.
    """

    def __init__(self, min_crops: int = 10) -> None:
        from sklearn.cluster import KMeans

        self.min_crops = min_crops
        self._kmeans: Optional[KMeans] = None
        self._fitted = False

    def fit(self, crops: List[np.ndarray]) -> bool:
        """
        Fit KMeans on a list of BGR player crops.
        Returns True if fitting succeeded, False if insufficient data.
        """
        from sklearn.cluster import KMeans

        features = []
        for crop in crops:
            feat = _extract_torso_feature(crop)
            if feat is not None:
                features.append(feat)

        if len(features) < self.min_crops:
            logger.warning(
                "TeamClassifier: only %d valid crops (need %d) — "
                "team labels will remain unknown.",
                len(features),
                self.min_crops,
            )
            self._fitted = False
            return False

        X = np.stack(features)
        self._kmeans = KMeans(n_clusters=2, n_init=10, random_state=42)
        self._kmeans.fit(X)
        self._fitted = True
        logger.info(
            "TeamClassifier fitted on %d crops.", len(features)
        )
        return True

    @property
    def is_fitted(self) -> bool:
        return self._fitted

    def predict(self, crop_bgr: np.ndarray) -> int:
        """
        Return cluster index (0 or 1) for a single crop.
        Returns -1 if not fitted or feature extraction fails.
        """
        if not self._fitted or self._kmeans is None:
            return -1

        feat = _extract_torso_feature(crop_bgr)
        if feat is None:
            return -1

        return int(self._kmeans.predict(feat.reshape(1, -1))[0])

    def predict_batch(self, crops: List[np.ndarray]) -> List[int]:
        """Return a list of cluster indices (or -1) for a batch of crops."""
        return [self.predict(c) for c in crops]
