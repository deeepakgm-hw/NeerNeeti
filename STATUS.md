# NeerNeeti Status

## Current Step
Step 6: Fairness Ledger, Field Update, Farmer View, and Share Card complete.

## What is done
- Step 1–5: Scaffold, pure-Python engine, FastAPI + SQLite + Weather, Dashboard + Water Clock + i18n, PowerPulse replanning.
- Step 6: Built `Ledger.tsx` (6 pot SVG gauges, 7/14d toggle, daily ratio strip, nudge cap selector `0 / 0.04 / 0.08 / 0.15`, delivery log, empty benchmark state), `FieldUpdate.tsx` (Touch-the-soil mobile cards + optional probe %), `FarmerView.tsx` (mobile turn card, window strip, WhyThisTurn, attendance/swap actions), and `ShareCard.tsx` (bilingual WhatsApp card + Canvas PNG export). Added `test_nudge_cap_change_updates_next_plan` (16/16 pytest tests passing, `npm run build` passing).

## How to run
- Backend: `.\scripts.ps1 backend` (or `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001`)
- Frontend: `.\scripts.ps1 frontend` (or `cd frontend && npm run dev`)
- Tests: `.\scripts.ps1 test`

## What is next
- Step 7: Build Sabha Mode (lanes, 6 farmer vote buttons, quorum lock, concern log, confirm → Deliver logging form) and show confirmed status in Farmer View.
