"""
MatchPulse backend configuration.
All paths are resolved relative to this file's parent so the server can be
started from any working directory.
"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Absolute path to backend/ and repo root directories
_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
_REPO_ROOT = _BACKEND_ROOT.parent
_DATA_ROOT = _REPO_ROOT / "data" if (_REPO_ROOT / "data").exists() else _BACKEND_ROOT / "data"


class Settings(BaseSettings):
    # ── General ──────────────────────────────────────────────────────────────
    PROJECT_NAME: str = "MatchPulse API"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api"

    # ── CORS ─────────────────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # ── Storage directories (outside source tree) ─────────────────────────────
    UPLOAD_DIR: Path = _DATA_ROOT / "uploads"
    OUTPUT_DIR: Path = _DATA_ROOT / "outputs"
    MODELS_DIR: Path = _DATA_ROOT / "models"


    # ── Upload / processing limits ────────────────────────────────────────────
    MAX_UPLOAD_BYTES: int = 500 * 1024 * 1024  # 500 MB
    ALLOWED_EXTENSIONS: set[str] = {".mp4", ".avi", ".mov", ".mkv", ".webm"}

    # ── Pipeline settings ─────────────────────────────────────────────────────
    # Process every N-th frame (1 = every frame)
    FRAME_STRIDE: int = 1
    # Resize width for inference; None keeps native resolution
    INFERENCE_WIDTH: int | None = 1280
    # Minimum YOLO confidence to keep a detection
    DETECTION_CONF: float = 0.3
    # Minimum player crops before attempting team clustering
    TEAM_MIN_CROPS: int = 10
    # Trail length (frames) drawn on annotated video
    TRAIL_LENGTH: int = 30

    # ── Pitch mapping settings (Phase 2) ──────────────────────────────────────
    PITCH_LENGTH_METERS: float = 105.0
    PITCH_WIDTH_METERS: float = 68.0
    PITCH_MODEL_PATH: Path = _DATA_ROOT / "models" / "football-pitch-detection.pt"

    # ── Football-specific model download URLs (Roboflow) ──────────────────────
    PLAYER_MODEL_URL: str = (
        "https://github.com/roboflow/sports/releases/download/0.0.0/"
        "football-player-detection.pt"
    )
    BALL_MODEL_URL: str = (
        "https://github.com/roboflow/sports/releases/download/0.0.0/"
        "football-ball-detection.pt"
    )
    PITCH_MODEL_URL: str = (
        "https://drive.google.com/uc?id=1Ma5Kt86tgpdjCTKfum79YMgNnSjcoOyf"
    )


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    def ensure_dirs(self) -> None:
        """Create storage directories if they do not already exist."""
        for d in (self.UPLOAD_DIR, self.OUTPUT_DIR, self.MODELS_DIR):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
