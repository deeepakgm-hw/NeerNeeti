# NeerNeeti Status

## Current Step
Step 9: Polish, hardening, Reset demo data, About & honest limits, README, and smoke tests complete.

## What is done
- Step 1–8: Full backend engine, SQLite persistence, Open-Meteo weather with cache/sample fallback, Dashboard, Water Clock, PowerPulse replanning, Fairness Ledger + 30-day Benchmark, Field Update, Farmer View, Share Card, Sabha Mode.
- Step 9: Added `Reset demo data` button (`POST /api/reset`), offline weather fallback notice, `About.tsx` (honest limits + related work credits), error state in `Ledger.tsx`, full `README.md`, Playwright smoke test (`frontend/tests/demo_path.spec.ts`), and `test_full_demo_path_end_to_end` (`18/18` pytest passing, `npm run build` passing).

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 10: Freeze build, tag `demo-ready`, create one-command start script, pre-demo checklist, and `docs/PITCH_NOTES.md`.
