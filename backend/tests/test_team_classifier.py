"""
Tests for team classifier: fitting, prediction, edge cases.
No GPU required.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.services.team_classifier import TeamClassifier, _extract_torso_feature


# ── Feature extraction ────────────────────────────────────────────────────────

def test_feature_extraction_valid_crop():
    crop = np.random.randint(0, 255, (80, 40, 3), dtype=np.uint8)
    feat = _extract_torso_feature(crop)
    assert feat is not None
    assert feat.ndim == 1
    assert feat.shape[0] > 0


def test_feature_extraction_too_small():
    tiny = np.zeros((5, 3, 3), dtype=np.uint8)
    feat = _extract_torso_feature(tiny)
    assert feat is None


# ── TeamClassifier ────────────────────────────────────────────────────────────

def _make_red_crop(n: int = 20) -> list:
    """BGR red-jersey crops."""
    return [np.full((80, 40, 3), (0, 0, 200), dtype=np.uint8) for _ in range(n)]


def _make_blue_crop(n: int = 20) -> list:
    """BGR blue-jersey crops."""
    return [np.full((80, 40, 3), (200, 0, 0), dtype=np.uint8) for _ in range(n)]


def test_fit_succeeds_with_enough_crops():
    clf = TeamClassifier(min_crops=10)
    crops = _make_red_crop(15) + _make_blue_crop(15)
    assert clf.fit(crops) is True
    assert clf.is_fitted


def test_fit_fails_with_too_few_crops():
    clf = TeamClassifier(min_crops=10)
    crops = _make_red_crop(3)  # fewer than min_crops
    assert clf.fit(crops) is False
    assert not clf.is_fitted


def test_predict_returns_minus_one_when_not_fitted():
    clf = TeamClassifier(min_crops=5)
    crop = np.zeros((80, 40, 3), dtype=np.uint8)
    assert clf.predict(crop) == -1


def test_predict_returns_valid_cluster_when_fitted():
    clf = TeamClassifier(min_crops=5)
    crops = _make_red_crop(10) + _make_blue_crop(10)
    clf.fit(crops)
    result = clf.predict(_make_red_crop(1)[0])
    assert result in (0, 1)


def test_predict_batch_length():
    clf = TeamClassifier(min_crops=5)
    crops_fit = _make_red_crop(10) + _make_blue_crop(10)
    clf.fit(crops_fit)
    predictions = clf.predict_batch(_make_red_crop(5))
    assert len(predictions) == 5
    assert all(p in (0, 1) for p in predictions)


def test_predict_tiny_crop_returns_minus_one():
    clf = TeamClassifier(min_crops=5)
    crops = _make_red_crop(10) + _make_blue_crop(10)
    clf.fit(crops)
    tiny = np.zeros((4, 3, 3), dtype=np.uint8)
    assert clf.predict(tiny) == -1
