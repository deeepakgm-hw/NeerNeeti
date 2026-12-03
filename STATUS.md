# NeerNeeti Status

## Current Step
Step 5: PowerPulse replanning, changed chips, receipts, and tests complete.

## What is done
- Step 1: Scaffolded `backend/` (FastAPI + venv), `frontend/` (React + Vite + Tailwind + assets), `scripts.ps1`, `README.md`.
- Step 2: Implemented pure-Python engine in `backend/app/engine/` (`crops.py`, `waterbalance.py`, `needscore.py`, `ledger.py`, `allocator.py`, `scheduler.py`, `seed_village.py`) and 7 invariant tests.
- Step 3: Implemented `soil_input.py`, `explain.py` + `explain_kn.json`, `replan.py`, `weather.py`, `db.py`, `seed.py`, `schemas.py`, all REST endpoints in `main.py`, and `tests/test_api.py`.
- Step 4: Built global EN/ಕನ್ನಡ i18n, typed API client, `TopNav`, `WaterClock` SVG, `TurnList`, `NeedScoreBreakdown`, `SabhaLoop`, and `Dashboard` page.
- Step 5: Refined `replan.py` (preserving pre-event deliveries and active power-window arcs), added `tests/test_replan.py` (15/15 pytest tests passing), wired Dashboard scenario toggles (`Normal supply`, `30% less water`, `Power cut to 08:30`), `"Replanned at HH:MM"` status note, `"Changed:"` chips, and PowerPulse receipts list.

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 6: Build Fairness Ledger, Field Update (Touch the soil), Farmer View, and Share Card (with PNG download).
