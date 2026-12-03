# NeerNeeti Status

## Current Step
Login, Dynamic Farmer Management & Real-Time WebSocket Sync complete on branch `feat/farmer-auth-live-sync` (branched from `main` after merging & pushing Tasks 2–4).

## What is done
- Tasks 0B–4 merged & pushed to `origin/main` (`a37d187`).
- Login, Dynamic Farmer Onboarding & Live Sync (`feat/farmer-auth-live-sync`):
  - `db.py`, `seed.py`, `auth.py`: `farmers`, `sessions`, `app_meta` tables, `scrypt` PIN hashing (`0000` Coordinator / `1234` Farmers, Demo/Local Only), SQLite WAL + `busy_timeout`.
  - `quorum.py`, `main.py`: Dynamic majority quorum `floor(N/2) + 1`, frozen participant list per Sabha session, optional polygon on `POST /api/plots` with village-median distance fallback, soft farmer deactivation (`PATCH /api/farmers/{id}/status`).
  - `ws.py`, `useWebSocketSync.ts`: Native FastAPI `/ws` real-time sync with versioned envelopes, persist-then-broadcast, reconnect resync, and `Live` indicator.
  - `Login.tsx`, `AddFarmerModal.tsx`, `TopNav.tsx`, `Dashboard.tsx`, `ShareCard.tsx`, `FarmerView.tsx`, `SabhaMode.tsx`, `Ledger.tsx`: Uploaded farmland hero + `NN` monogram logo, optional `/login`, 1-tap demo role switch, and multi-tab live voting.
  - Tests: `43 passed` (`pytest`), `npm run build` passed, `3 passed` (`npx playwright test --workers=1`).

## How to run
- One-command demo start: `.\start-demo.ps1`
- Backend: `.\scripts.ps1 backend` (port 8001)
- Frontend: `.\scripts.ps1 frontend` (port 5173)
- Backend tests: `.\scripts.ps1 test`
- Playwright E2E: `cd frontend; npx playwright test`

## What is next
- Resume Task 5+ from Master Prompt v2 when ready.
