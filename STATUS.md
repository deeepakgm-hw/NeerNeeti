# NeerNeeti Status

## Current Step
Task 1 (Land Map "Jala-Naksha") complete on branch `feat/land-map` (tagged `land-map-done`).

## What is done
- Task 0B: Honest benchmark metrics, 3-policy comparison, hardcoded UI fixes, Playwright E2E.
- Task 1 (Stages M1–M4):
  - M1 Backend: `geo.py`, `test_geo.py`, idempotent `db.py` migration, `seed.py` Davangere farmland polygons, `GET /api/map`, `PUT /api/borewell`, `POST /api/plots/{id}/polygon`, `POST /api/plots`, `test_map_api.py` (28/28 pytest passing).
  - M2 Static Map: `LeafletMap.tsx` (OSM tiles + 3-error/offline CSS grid fallback, SVG borewell, tier polygons + stroke patterns, channel lines), `PlotDetailPanel.tsx`, `/map` route & `TopNav` tab.
  - M3 Flow & Time Slider: animated channel dashes (`prefers-reduced-motion` aware), `06:00–20:00` 5-min slider with Play/Pause (`1 hr / 3s`), `Plan time` panel, shared `ScenarioToggle` + receipts.
  - M4 Tools & Polish: `"Set borewell here"` + `"Reset village location"`, `"Draw field"` bonus tool (`@turf/area`), legend, accessible `"Plots near the borewell"` list, `land_map.spec.ts` + `demo_path.spec.ts` (2/2 Playwright passing), `README.md`, `PRE_DEMO_CHECKLIST.md`.

## How to run
- One-command demo start: `.\start-demo.ps1`
- Backend: `.\scripts.ps1 backend` (port 8001)
- Frontend: `.\scripts.ps1 frontend` (port 5173)
- Backend tests: `.\scripts.ps1 test`
- Playwright E2E: `cd frontend; npx playwright test`

## What is next
- Task 1: Land Map "Jala-Naksha" (when approved).
