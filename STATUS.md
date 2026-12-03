# NeerNeeti Status

## Current Step
Step 4: Dashboard, Water Clock, NeedScore Breakdown, Sabha Loop, and EN/KN i18n complete.

## What is done
- Step 1: Scaffolded `backend/` (FastAPI + venv), `frontend/` (React + Vite + Tailwind + assets), `scripts.ps1`, `README.md`.
- Step 2: Implemented pure-Python engine in `backend/app/engine/` (`crops.py`, `waterbalance.py`, `needscore.py`, `ledger.py`, `allocator.py`, `scheduler.py`, `seed_village.py`) and 7 invariant tests.
- Step 3: Implemented `soil_input.py`, `explain.py` + `explain_kn.json`, `replan.py`, `weather.py`, `db.py`, `seed.py`, `schemas.py`, all REST endpoints in `main.py`, and `tests/test_api.py` (12/12 tests passing).
- Step 4: Built global EN/ಕನ್ನಡ i18n (`src/i18n/`), typed API client (`src/api/client.ts`), `TopNav`, `WaterClock` SVG (`viewBox 500`), `TurnList` with expandable `WhyThisTurn` cards, `NeedScoreBreakdown` (5 bars), `SabhaLoop`, and `Dashboard` page. Verified in browser at 1440px and 390px with zero horizontal overflow.

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 5: Wire PowerPulse replanning (`Normal`, `30% less water`, `Power cut to 08:30`), before/after receipts, changed chips, and PowerPulse unit tests.
