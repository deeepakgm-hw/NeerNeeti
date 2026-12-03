# NeerNeeti (ನೀರುನೀತಿ)

Decision-support tool for a six-farmer group sharing one borewell. NeerNeeti estimates plot urgency (NeedScore), allocates available water fairly (OR-Tools GLOP), fits turns into pump power windows, tracks fairness over days (FairShare Ledger), replans on outages (PowerPulse), and explains every turn in English and Kannada (WhyThisTurn). The group reviews and approves the plan in Sabha Mode. It recommends; the group decides. It never controls pumps.

> **Disclaimer:** Crop and soil parameters are illustrative starting values, not agronomic advice. Simulation results are not field data.

## Key Features

- **NeedScore & Water Balance:** Estimates daily plot irrigation urgency from crop, soil, and weather data.
- **Fair Water Allocation (OR-Tools GLOP):** Computes equitable turn durations within shared borewell capacity.
- **Pump Power Window Scheduling & Water Clock:** Fits irrigation turns into available electricity windows.
- **PowerPulse Replanning:** Dynamically adjusts remaining turns when unexpected power outages occur.
- **FairShare Ledger & Benchmark:** Tracks cumulative water fairness across days and includes a 30-day seeded benchmark simulation.
- **Sabha Mode & Farmer Workflows:** Supports group quorum approval, field updates, individual farmer views, and shareable summary cards.
- **Bilingual Explanations (English & Kannada):** Explains every irrigation turn (`WhyThisTurn`) and UI label in both English and Kannada.
- **Soil Photo Assist (Tier A/B):** Optional visual moisture estimation from soil root-zone photos. Uses calibrated image analysis (Tier A) to suggest dry/moist/wet states with human-in-the-loop confirmation. Strips all EXIF location metadata for privacy.

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, SQLite, Google OR-Tools (GLOP), NumPy, pytest
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS

## Project Structure

```text
NeerNeeti/
├── backend/
│   ├── app/
│   │   ├── engine/        # Allocation, NeedScore, water balance, replanning, ledger, benchmark
│   │   ├── main.py        # FastAPI application and API routes
│   │   ├── db.py          # SQLite persistence
│   │   ├── schemas.py     # Pydantic request/response models
│   │   ├── seed.py        # Initial seed data
│   │   └── weather.py     # Weather data integration
│   ├── tests/             # Pytest suite (engine, API, replan, benchmark, health)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/           # API client
│   │   ├── components/    # WaterClock, TurnList, SabhaLoop, NeedScoreBreakdown, TopNav
│   │   ├── i18n/          # English (en.json) and Kannada (kn.json) translations
│   │   ├── pages/         # Dashboard, SabhaMode, Ledger, FieldUpdate, FarmerView, ShareCard
│   │   └── utils/         # Formatting helpers
│   ├── package.json
│   └── vite.config.ts     # Dev server on port 5173 with /api proxy to port 8001
├── design-reference/      # Standalone UI design mockup and reference assets (Main.dc.html)
├── scripts.ps1            # PowerShell helper to run backend, frontend, or tests
└── STATUS.md              # Implementation progress log
```

## Prerequisites

- **Python** (with `venv` and `pip`)
- **Node.js & npm**

## Setup

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Frontend

```powershell
cd frontend
npm install
```

## Run commands (Windows PowerShell)

From the repository root using `scripts.ps1`:

```powershell
# Run backend (port 8001)
.\scripts.ps1 backend

# Run frontend (port 5173, proxies /api to backend)
.\scripts.ps1 frontend

# Run backend tests
.\scripts.ps1 test
```

Or run directly in each directory:

```powershell
# Backend
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001

# Frontend
cd frontend
npm run dev

# Tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Implementation Status

- **Completed (Steps 1–8):** Core allocation/NeedScore/water-balance engine, FastAPI + SQLite + weather integration, Dashboard with Water Clock & bilingual i18n (`en`/`kn`), PowerPulse replanning, FairShare Ledger, Field Update, Farmer View, Share Card, Sabha Mode quorum workflow, and the 30-day seeded benchmark simulation (`backend/app/engine/benchmark.py` and Ledger Benchmark panel).
- **Planned (Step 9):** Polish and hardening (full demo path check, loading/error states, reset demo data button, responsive/keyboard audit, Playwright smoke test, and About & honest limits). See [STATUS.md](STATUS.md) for the latest progress log.
