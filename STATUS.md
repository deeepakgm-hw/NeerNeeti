# NeerNeeti Status

## Current Step
Step 2: Pure-Python engine complete.

## What is done
- Step 1: Scaffolded `backend/` (FastAPI + venv), `frontend/` (React + Vite + Tailwind + assets), `scripts.ps1`, `README.md`.
- Step 2: Implemented pure-Python engine in `backend/app/engine/` (`crops.py`, `waterbalance.py`, `needscore.py`, `ledger.py`, `allocator.py` with OR-Tools two-stage GLOP, `scheduler.py`, `seed_village.py`) and 7 invariant tests in `backend/tests/test_engine.py` (8/8 tests passing).

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 3: Build the FastAPI endpoints, SQLite persistence, and Open-Meteo weather client with cached/sample fallback.
