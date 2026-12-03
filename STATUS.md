# NeerNeeti Status

## Current Step
Task 0B complete (honest benchmark metrics, 3-policy comparison, hardcoded UI fixes, Playwright E2E passing).

## What is done
- Steps 1–10: Full NeerNeeti app, docs, and `demo-ready` / `demo-ready-b` tags.
- Task 0B:
  - Housekeeping: tagged `demo-ready-b`, removed accidental root `package-lock.json` and ignored it in `.gitignore`.
  - Benchmark honesty (`benchmark.py`, `benchmark_results.json`): renamed unmet metrics to `critical_deficit_litre_days` / `total_deficit_litre_days` with explanation, added flow-based `critical_need_met_pct`, `total_need_met_pct`, and `supply_unused_L`, and added `area_proportional` water-filling baseline.
  - UI & API fixes: `POST /api/plan` returns `quorum` and `weights`; `NeedScoreBreakdown.tsx` reads `weights` from API; `SabhaMode.tsx` derives window lanes dynamically from `plan.supply_summary.windows`; `Dashboard.tsx` uses `frontend/src/constants/scenarios.ts`; `Ledger.tsx` displays the 3-policy table and honest trade-off summary.
  - Tests: 19/19 backend pytest tests passing, `npm run build` passing, Playwright (`@playwright/test` + Chromium) installed and `tests/demo_path.spec.ts` passing (1/1).

## How to run
- One-command demo start: `.\start-demo.ps1`
- Backend: `.\scripts.ps1 backend` (port 8001)
- Frontend: `.\scripts.ps1 frontend` (port 5173)
- Backend tests: `.\scripts.ps1 test`
- Playwright E2E: `cd frontend; npx playwright test`

## What is next
- Task 1: Land Map "Jala-Naksha" (when approved).
