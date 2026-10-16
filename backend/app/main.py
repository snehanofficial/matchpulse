"""
MatchPulse FastAPI application entry point.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes.jobs import router as jobs_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create required storage directories before accepting requests."""
    settings.ensure_dirs()
    logger.info(
        "MatchPulse backend starting. uploads=%s outputs=%s models=%s",
        settings.UPLOAD_DIR, settings.OUTPUT_DIR, settings.MODELS_DIR,
    )
    yield
    logger.info("MatchPulse backend shutting down.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "MatchPulse — AI-powered football player and ball tracking "
        "with attack-transition analysis."
    ),
    lifespan=lifespan,
)

if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(jobs_router)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/api/health", tags=["health"])
async def health_check():
    """Return application health, inference device, and model directory status."""
    device = "unknown"
    model_ready = False
    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        player_pt = settings.MODELS_DIR / "football-player-detection.pt"
        ball_pt   = settings.MODELS_DIR / "football-ball-detection.pt"
        model_ready = player_pt.exists() and ball_pt.exists()
    except ImportError:
        device = "cpu (torch not installed)"

    return {
        "status": "ok",
        "device": device,
        "model_ready": model_ready,
        "version": settings.VERSION,
    }
