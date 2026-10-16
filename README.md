# MatchPulse

AI-powered football player and ball tracking application with attack-transition analysis.

## Repository Structure

```text
matchpulse/
├── frontend/                       # React 19 + TypeScript + Vite + Tailwind CSS v4
│   ├── public/
│   ├── src/
│   │   ├── app/                    # App entry component & QueryClient providers
│   │   ├── assets/                 # Static assets
│   │   ├── components/             # Reusable UI & layout components
│   │   ├── features/               # Domain feature modules (analysis, events, video)
│   │   ├── hooks/                  # Custom React hooks
│   │   ├── lib/                    # Shared utility libraries
│   │   ├── pages/                  # Page-level route views
│   │   ├── styles/                 # Tailwind global styles and generated token CSS
│   │   └── types/                  # TypeScript interface declarations
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── tsconfig.json
│   └── vite.config.ts
├── backend/                        # FastAPI + Python 3.11 + uv
│   ├── app/
│   │   ├── api/                    # API route definitions
│   │   ├── core/                   # Application configuration & settings
│   │   ├── schemas/                # Pydantic schemas
│   │   ├── services/               # Domain & analysis business logic
│   │   ├── utils/                  # Helper utilities
│   │   └── main.py                 # FastAPI application entry point
│   ├── tests/                      # Pytest test suite
│   ├── .python-version             # Python 3.11
│   ├── pyproject.toml              # Project metadata & dependencies
│   └── uv.lock                     # uv lockfile
├── docs/                           # Project documentation
│   └── README.md
├── scripts/                        # Automation & token generation scripts
│   └── generate-tokens.js          # Deterministic token generator from JSON
├── .gitignore                      # Git ignore rules for node, python, media, caches
├── matchpulse-design-tokens.json   # Single source of truth for design tokens
└── README.md
```

---

## Getting Started

### Prerequisites

- **Node.js**: v22+ (LTS)
- **pnpm**: v12+
- **Python**: 3.11
- **uv**: v0.5+

---

### Backend Setup

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Synchronize virtual environment and install dependencies:
   ```bash
   uv sync
   ```

3. Start the FastAPI development server:
   ```bash
   uv run uvicorn app.main:app --reload --port 8000
   ```

4. Verify health endpoint:
   ```bash
   curl http://127.0.0.1:8000/api/health
   ```
   Expected response:
   ```json
   {"status":"healthy","service":"matchpulse-backend","version":"0.1.0"}
   ```

---

### Frontend Setup

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   pnpm install
   ```

3. (Optional) Regenerate design tokens from `matchpulse-design-tokens.json`:
   ```bash
   pnpm run tokens:generate
   ```

4. Start the Vite development server:
   ```bash
   pnpm run dev
   ```

5. Type-check and build:
   ```bash
   pnpm exec tsc --noEmit
   pnpm run build
   ```

---

### Design Tokens

The design tokens reside at [`matchpulse-design-tokens.json`](./matchpulse-design-tokens.json). Whenever changes are made to the token specifications, run:

```bash
node scripts/generate-tokens.js
```

This updates [`frontend/src/styles/tokens.css`](./frontend/src/styles/tokens.css) deterministically.
