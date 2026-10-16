"""
Shared pytest configuration.
Redirects storage directories to a temporary location for all unit tests.
"""
from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True, scope="session")
def _isolated_storage(tmp_path_factory):
    """
    Patch settings paths to a temp directory so tests don't touch the project tree.
    Must run before any route handlers import settings.
    """
    from app.core.config import settings

    orig_models = settings.MODELS_DIR

    base = tmp_path_factory.mktemp("matchpulse_test_data")
    upload = base / "uploads"
    output = base / "outputs"
    upload.mkdir()
    output.mkdir()

    settings.UPLOAD_DIR = upload
    settings.OUTPUT_DIR = output

    # If real weights exist in the repo, preserve MODELS_DIR so integration tests work
    if not (orig_models / "football-player-detection.pt").exists():
        models = base / "models"
        models.mkdir()
        settings.MODELS_DIR = models

    yield base

