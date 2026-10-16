# MatchPulse Backend

FastAPI service for MatchPulse football tracking and transition analysis.

## Requirements
- Python 3.11
- [uv](https://docs.astral.sh/uv/) package manager

## Setup

1. Create virtual environment and synchronize dependencies:
```bash
uv sync
```

2. Run the development server:
```bash
uv run uvicorn app.main:app --reload --port 8000
```

3. Health check:
```bash
curl http://127.0.0.1:8000/api/health
```
