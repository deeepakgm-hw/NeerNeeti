# NeerNeeti Status

## Current Step
Step 1: Scaffold complete.

## What is done
- Unpacked `design-reference/` (read-only).
- Created `backend/` with FastAPI `/api/health`, CORS for Vite, `requirements.txt`, Python 3.14 venv, `pytest.ini`, and `tests/test_health.py` (1 passed).
- Created `frontend/` with React, Vite, TypeScript, Tailwind CSS theme tokens (palette + Bricolage Grotesque, Inter, Noto Sans Kannada), `/api` proxy to port 8001, and copied `design-reference/assets/` into `frontend/src/assets/`.
- Verified backend `/api/health` (`ok`), `npm run build`, and live browser rendering of NeerNeeti + EN/ಕನ್ನಡ toggle.
- Added root `scripts.ps1`, `README.md`, and `.gitignore`.

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 2: Implement the pure-Python engine in `backend/app/engine/` and its pytest invariant suite.
