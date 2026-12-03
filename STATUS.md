# NeerNeeti Status

## Current Step
Step 7: Sabha Mode, quorum voting, concern log, and Deliver step complete.

## What is done
- Step 1–6: Scaffold, pure-Python engine, FastAPI + SQLite + Weather, Dashboard + Water Clock + i18n, PowerPulse replanning, Fairness Ledger, Field Update, Farmer View, Share Card.
- Step 7: Built `SabhaMode.tsx` (morning/evening turn lanes, 6 farmer vote buttons cycling `none / agree / concern`, optional concern notes & concern log, quorum lock `4 of 6`, Confirm plan, and the Deliver step form logging actual litres into `deliveries`). Updated `FarmerView.tsx` to display `Confirmed by X / 6` and `get_plan` in `main.py` to return `quorum` and `agree_count`. Tested quorum + confirm + delivery flow (`16/16` pytest passing, `npm run build` passing).

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 8: Implement the 30-day seeded benchmark simulation (`benchmark.py` → `benchmark_results.json`), API endpoint, and Ledger Benchmark panel.
