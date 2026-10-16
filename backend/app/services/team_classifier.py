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

# Number of histogram bins per HSV and LAB channel
_H_BINS = 16
_S_BINS = 8
_L_BINS = 8
_AB_BINS = 8


def _extract_torso_feature(crop_bgr: np.ndarray) -> Optional[np.ndarray]:
    """
    Return a normalized color feature vector for the player's jersey.

    Techniques:
    1. Torso Isolation: Takes the central 60% horizontally and vertical region
       between 15% and 52% of the bounding box to isolate the jersey and avoid
       head/neck, shorts, and background flanks.
    2. Grass Masking: Filters out green pitch pixels to prevent background
       grass from contaminating kit color clustering.
    3. Multi-space color representation: Combines HSV (hue + saturation for colored kits)
       and CIELAB (lightness + chromatic a*, b* for white, black, gray kits).
    """
    h, w = crop_bgr.shape[:2]
    if h < 20 or w < 10:
        return None

    # Focus on central jersey region
    y_start = int(0.15 * h)
    y_end = max(y_start + 6, int(0.52 * h))
    x_start = int(0.20 * w)
    x_end = max(x_start + 6, int(0.80 * w))

    torso = crop_bgr[y_start:y_end, x_start:x_end]
    if torso.size == 0 or torso.shape[0] < 4 or torso.shape[1] < 4:
        return None

    hsv = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(torso, cv2.COLOR_BGR2LAB)

    # Grass suppression mask: green pitch pixels are ignored
    # Green in OpenCV HSV: H in [35, 85], S in [40, 255], V in [30, 255]
    lower_green = np.array([35, 40, 30], dtype=np.uint8)
    upper_green = np.array([85, 255, 255], dtype=np.uint8)
    grass_mask = cv2.inRange(hsv, lower_green, upper_green)
    non_grass_mask = cv2.bitwise_not(grass_mask)

    # If almost all pixels in the torso crop are grass, fall back to entire torso
    mask = non_grass_mask if cv2.countNonZero(non_grass_mask) > 10 else None

    # 1. HSV Histogram (H & S)
    hist_hs = cv2.calcHist(
        [hsv], [0, 1], mask, [_H_BINS, _S_BINS], [0, 180, 0, 256]
    )
    cv2.normalize(hist_hs, hist_hs, 0, 1, cv2.NORM_MINMAX)

    # 2. LAB Histogram (L & a*) for robust handling of white/black/grey
    hist_la = cv2.calcHist(
        [lab], [0, 1], mask, [_L_BINS, _AB_BINS], [0, 256, 0, 256]
    )
    cv2.normalize(hist_la, hist_la, 0, 1, cv2.NORM_MINMAX)

    combined = np.concatenate([hist_hs.flatten(), hist_la.flatten()])
    norm = np.linalg.norm(combined)
    if norm > 1e-6:
        combined /= norm
    return combined


class TeamClassifier:
    """
    Two-team colour classifier with appearance prototyping and confidence scoring.
    Must call `fit(crops)` before `predict(crop)`.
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
        self._kmeans = KMeans(n_clusters=2, n_init=15, random_state=42)
        self._kmeans.fit(X)
        self._fitted = True
        logger.info("TeamClassifier fitted on %d crops.", len(features))
        return True

    @property
    def is_fitted(self) -> bool:
        return self._fitted

    def predict(self, crop_bgr: np.ndarray) -> int:
        """
        Return cluster index (0 or 1) for a single crop.
        Returns -1 if not fitted or feature extraction fails.
        """
        cluster, _ = self.predict_with_confidence(crop_bgr)
        return cluster

    def predict_with_confidence(self, crop_bgr: np.ndarray) -> Tuple[int, float]:
        """
        Return (cluster_index, confidence_score) in [0.0, 1.0].
        Confidence is based on relative Euclidean distance to cluster centers.
        """
        if not self._fitted or self._kmeans is None:
            return -1, 0.0

        feat = _extract_torso_feature(crop_bgr)
        if feat is None:
            return -1, 0.0

        # Distance to both cluster centers
        centers = self._kmeans.cluster_centers_
        d0 = float(np.linalg.norm(feat - centers[0]))
        d1 = float(np.linalg.norm(feat - centers[1]))

        tot = d0 + d1
        if tot < 1e-6:
            return int(self._kmeans.predict(feat.reshape(1, -1))[0]), 0.5

        if d0 < d1:
            conf = (d1 - d0) / tot
            return 0, float(min(1.0, max(0.0, conf)))
        else:
            conf = (d0 - d1) / tot
            return 1, float(min(1.0, max(0.0, conf)))

    def predict_batch(self, crops: List[np.ndarray]) -> List[int]:
        """Return a list of cluster indices (or -1) for a batch of crops."""
        return [self.predict(c) for c in crops]
