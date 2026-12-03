# NeerNeeti Status

## Current Step
Task 2 (Tail-End Shield) complete on branch `feat/tail-end-shield`.

## What is done
- Task 0B & Task 1 (`feat/land-map` merged into `main` and pushed to `origin/main`).
- Task 2 (Tail-End Shield):
  - `backend/app/engine/conveyance.py`: illustrative conveyance-loss model (`channel`: 6%/100m capped at 35%, `pipe`: 1%/100m capped at 10%).
  - `db.py`, `seed.py`, `schemas.py`, `main.py`: `tail_end_shield` setting (default Off), pump-head demand compensation (`demand_L / delivery_factor`), and `field_litres` / `conveyance_loss_L` on plan plots.
  - `test_conveyance.py`: unit & API tests for conveyance loss and toggle (30/30 pytest passing).
  - Frontend (`client.ts`, `en.json`, `kn.json`, `TurnList.tsx`, `SabhaMode.tsx`, `Dashboard.tsx`): Tail-End Shield toggle, `"At field"` loss chip, and `field_litres` default in Deliver form.

## How to run
- One-command demo start: `.\start-demo.ps1`
- Backend: `.\scripts.ps1 backend` (port 8001)
- Frontend: `.\scripts.ps1 frontend` (port 5173)
- Backend tests: `.\scripts.ps1 test`
- Playwright E2E: `cd frontend; npx playwright test`

## What is next
- Task 1: Land Map "Jala-Naksha" (when approved).
