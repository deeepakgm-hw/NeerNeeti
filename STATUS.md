# NeerNeeti Status

## Current Step
Step 3: API, SQLite persistence, and weather complete.

## What is done
- Step 1: Scaffolded `backend/` (FastAPI + venv), `frontend/` (React + Vite + Tailwind + assets), `scripts.ps1`, `README.md`.
- Step 2: Implemented pure-Python engine in `backend/app/engine/` (`crops.py`, `waterbalance.py`, `needscore.py`, `ledger.py`, `allocator.py`, `scheduler.py`, `seed_village.py`) and 7 invariant tests.
- Step 3: Implemented `soil_input.py`, `explain.py` + `explain_kn.json`, `replan.py`, `weather.py` (Open-Meteo + JSON cache + `sample_weather.json` fallback), `db.py` (SQLite tables), `seed.py`, `schemas.py`, all REST endpoints in `main.py`, and `tests/test_api.py` (12/12 tests passing).

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 4: Build the Dashboard page, Water Clock SVG component, WhyThisTurn cards, NeedScore breakdown, Sabha loop stepper, and global EN / ಕನ್ನಡ i18n.
