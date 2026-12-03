# NeerNeeti Status

## Current Step
Task 3 (Tamper-evident Passbook) complete on branch `feat/tamper-evident-passbook`.

## What is done
- Task 0B, Task 1 (`feat/land-map` merged to `main`), Task 2 (`feat/tail-end-shield`).
- Task 3 (Tamper-evident Passbook):
  - `backend/app/engine/passbook.py`: SHA-256 hash chain (`compute_delivery_hash`, `verify_hash_chain`), explicitly labelled `"Tamper-evident SHA-256 hash chain — not tamper-proof, not a blockchain."`
  - `db.py` & `seed.py`: `prev_hash` / `entry_hash` columns on `deliveries`, seeded & legacy backfill.
  - `main.py`: `/api/deliveries` hash-chained; `GET /api/passbook/verify` and `POST /api/passbook/tamper-demo`.
  - `test_passbook.py`: unit & API tests (32/32 pytest passing).
  - `Ledger.tsx`, `client.ts`, `en.json`, `kn.json`: Passbook verification card with latest hash, Verify button, and DEMO-ONLY tamper simulator.

## How to run
- One-command demo start: `.\start-demo.ps1`
- Backend: `.\scripts.ps1 backend` (port 8001)
- Frontend: `.\scripts.ps1 frontend` (port 5173)
- Backend tests: `.\scripts.ps1 test`
- Playwright E2E: `cd frontend; npx playwright test`

## What is next
- Task 1: Land Map "Jala-Naksha" (when approved).
