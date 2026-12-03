# NeerNeeti Status

## Current Step
Step 10: Build frozen (`demo-ready` tag).

## What is done
- Steps 1–9: Complete NeerNeeti backend, pure-Python engine, SQLite persistence, Open-Meteo weather with cache/sample fallback, React + Tailwind UI (Dashboard, Water Clock, PowerPulse replanning, Fairness Ledger + 30-day Benchmark, Field Update, Farmer View, Share Card with PNG export, Sabha Mode, About & Honest Limits), EN/ಕನ್ನಡ i18n, `README.md`, and 18/18 pytest tests.
- Step 10: Added one-command `start-demo.ps1`, `docs/PRE_DEMO_CHECKLIST.md`, and `docs/PITCH_NOTES.md` (4-minute demo script, 8 judge Q&As, simulation results from `benchmark_results.json`, known limitations). Tagged repo `demo-ready`.

## How to run
- One-command demo start: `.\start-demo.ps1`
- Backend: `.\scripts.ps1 backend` (port 8001)
- Frontend: `.\scripts.ps1 frontend` (port 5173)
- Tests: `.\scripts.ps1 test`

## What is next
- Feature freeze active. Only demo-breaking bug fixes permitted before judging.
