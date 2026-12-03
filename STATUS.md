# NeerNeeti Status

## Current Step
Task 4 (Lifeline Rule) complete on branch `feat/lifeline-rule`.

## What is done
- Task 0B, Task 1 (`feat/land-map` merged to `main`), Task 2 (`feat/tail-end-shield`), Task 3 (`feat/tamper-evident-passbook`).
- Task 4 (Lifeline Rule):
  - `crops.py` & `allocator.py`: `is_perennial` flag on `areca`, feasible `min_allocations_L` lower bounds in two-stage GLOP LP.
  - `db.py`, `seed.py`, `schemas.py`, `main.py`: `lifeline_pct` group setting (default `0.0`, options `0% / 15% / 25% / 35%`).
  - `test_lifeline.py`: unit & API tests for perennial lifeline protection (34/34 pytest passing).
  - `Dashboard.tsx`, `TurnList.tsx`, `client.ts`, `en.json`, `kn.json`: Lifeline selector and `"Perennial lifeline"` chip with illustrative-rule note.

## How to run
- One-command demo start: `.\start-demo.ps1`
- Backend: `.\scripts.ps1 backend` (port 8001)
- Frontend: `.\scripts.ps1 frontend` (port 5173)
- Backend tests: `.\scripts.ps1 test`
- Playwright E2E: `cd frontend; npx playwright test`

## What is next
- Task 1: Land Map "Jala-Naksha" (when approved).
