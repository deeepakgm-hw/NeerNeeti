# NeerNeeti Status

## Current Step
Step 8: 30-day seeded benchmark simulation and Ledger Benchmark panel complete.

## What is done
- Step 1–7: Scaffold, pure-Python engine, FastAPI + SQLite + Weather, Dashboard + Water Clock + i18n, PowerPulse replanning, Ledger, Field Update, Farmer View, Share Card, Sabha Mode.
- Step 8: Implemented `backend/app/engine/benchmark.py` (30-day seeded simulation, seed 42, 3 scenarios × 2 policies × 4 metrics), `GET /api/benchmark` & `POST /api/benchmark/run` in `main.py`, generated `backend/app/benchmark_results.json`, added `tests/test_benchmark.py` (17/17 pytest passing), and wired the Benchmark panel + `"Simulation, not a field result"` label into `Ledger.tsx`.

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 9: Polish and hardening (full demo path check, loading/error states, Reset demo data button, responsive/keyboard audit, Playwright smoke test, README, About & honest limits).
