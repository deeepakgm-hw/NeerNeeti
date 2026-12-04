# VasudhaMithra (ವಸುಧಾ ಮಿತ್ರ) · NeerNeeti

> **Your Land. Your Farm. Your Future.**  
> **Team Halfwave** · Unified Agricultural Intelligence, Land Governance & Shared-Borewell Water Network

VasudhaMithra connects **verified land identity** (Bhoomi) with **soil intelligence** (Mrida), **crop planning** (Fasal), **real-time shared water allocation** (NeerNeeti), **climate awareness** (Ritu), and **farmer assistance** (Sahay) in one unified platform.

---

## 1. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend (React 19 · Vite 8 · Tailwind v4 · Leaflet)"]
        LP["Public Landing Page (/)"]
        AUTH["SIH Login & Biometric Check (/login)"]
        INV["Invitation Join Preview (/join-borewell/:token)"]
        DASH["Unified Dashboard (/app)"]
        M1["Bhoomi · Land & GIS"]
        M2["Mrida · Soil Intelligence"]
        M3["Fasal · Crop Intelligence"]
        M4["NeerNeeti · Water, Map, Sabha, FairShare"]
        M5["Ritu · Climate & ET0"]
        M6["Sahay · Notifications, Reports & Voice"]
    end

    subgraph Proxy["Vite Dev / Reverse Proxy"]
        P1["/neerneeti-api/* -> :8005/api/*"]
        P2["/neerneeti-ws -> ws://:8005/ws"]
        P3["API Gateway -> :8000/*"]
    end

    subgraph GW["VasudhaMithra API Gateway (FastAPI :8000)"]
        OCR["Multi-script OCR & Field Extractor"]
        GIS["Spatial Consistency & Bhuvan/OSM GIS"]
        VER["Verification Desk & QR Public Verify"]
        SIH_AUTH["SMS OTP · Google SSO · OpenCV Face Check"]
    end

    subgraph NN["NeerNeeti Engine & Network (FastAPI :8005)"]
        GRP["Borewell Groups & SHA-256 Invitations"]
        OR["OR-Tools GLOP Allocator + NeedScore + Tail-End Shield"]
        SAB["Sabha Quorum & FairShare Hash-Chain"]
        AGRI["Mrida · Fasal · Ritu · Sahay Routers"]
        WS["Authenticated Group-Scoped WebSockets"]
    end

    subgraph DB["Persistence"]
        SQL["SQLite WAL / PostgreSQL + PostGIS"]
        WAPI["Open-Meteo Weather API (with Cache & Fallback)"]
    end

    LP --> AUTH --> DASH
    INV --> GRP
    DASH --> M1 & M2 & M3 & M4 & M5 & M6
    M1 --> P3 --> GW
    M2 & M3 & M4 & M5 & M6 --> P1 --> NN
    M4 <--> P2 <--> WS
    GW --> SQL
    NN --> SQL
    AGRI --> WAPI
```

---

## 2. End-to-End Product Flow

```mermaid
flowchart LR
    A["Public Landing (/)"] --> B["SIH Login (/login)"]
    B --> C["Upload Land Record (Bhoomi)"]
    C --> D["OCR Extraction & GIS Check"]
    D --> E["Admin / Officer Verification"]
    E --> F["Auto-Sync Verified Parcels to NeerNeeti"]
    F --> G["Create / Join Borewell Group (/join-borewell/:token)"]
    G --> H["OR-Tools Water Allocation + Jala-Naksha Map"]
    H --> I["Sabha Quorum Vote & Explicit Confirm"]
    I --> J["SHA-256 FairShare Ledger & Delivery Receipts"]
```

---

## 3. Six Connected Intelligence Modules

| Module | Purpose | Key Capabilities |
| :--- | :--- | :--- |
| **A. Bhoomi** (Land) | Foundation land identity | Multi-script OCR (Kannada/English), human Verification Desk, GeoJSON parcel validation, SHA-256 audit log, public QR verify (`/verify`), Citizen Voice Query (`/ask`), and auto-sync into NeerNeeti (`POST /api/groups/sync-vasudha-records`). |
| **B. Mrida** (Soil) | Soil health & observations | Farmer hand-feel observations (*Crumbles / Loose ball / Sticky*), lab soil profile entry (`pH`, `EC`, `OC`, `NPK` — never fabricated when missing), deterministic soil recommendations (`GET /api/agri/mrida/recommendations`), and clearly labelled *experimental* Dry/Wet photo calibration. |
| **C. Fasal** (Crops) | Crop planning & water demand | Transparent crop suitability across `Ragi`, `Paddy`, `Maize`, `Tomato`, `Areca` using parcel area, soil type, and `Ritu` weather (`GET /api/agri/fasal/recommendations`), plus persistent crop plans (`crop_records`). |
| **D. NeerNeeti** (Water) | Shared borewell coordination | Multi-farmer borewell groups, cryptographically random SHA-256-hashed invitations, OR-Tools allocation (`NeedScore`, `Tail-End Shield`, `Lifeline Rule`, `Water Clock`), PowerPulse shortage/power-cut replanning, Leaflet **Jala-Naksha** GIS map, **Sabha** voting (`floor(N/2)+1`), and **FairShare** SHA-256 ledger. **Principle:** *NeerNeeti recommends. The farmer group decides. It does not control pumps.* |
| **E. Ritu** (Climate) | Weather & irrigation context | Live/cached `ET₀` (mm/day) and 48h rainfall forecast (`GET /api/agri/ritu/weather`) with explicit source provenance (`live` / `cache` / `sample`) and uncertainty disclaimer. |
| **F. Sahay** (Assistance) | Reports & farmer support | Real-time group notifications, downloadable JSON Farm & Water Report (`GET /api/groups/my/report`), Citizen Voice Query, and verified `.gov.in` scheme links (PM-KISAN, Soil Health Card, PMFBY, Kisan Call Centre). |

---

## 4. Security, Privacy & Governance
- **Authentication:** SIH SMS OTP & Google SSO (`vasudha_token`) bridged to persistent per-farmer SQLite sessions (`nn_session` bearer tokens).
- **Authorization & Isolation:** Every group, parcel, soil, crop, and report endpoint verifies session ownership (`401` unauthenticated, `403` cross-farmer/non-member). Ownership checks run **before** geometry validation.
- **Invitation Security:** Tokens use `secrets.token_urlsafe(24)` and are stored **only as SHA-256 hashes** (`token_hash`) with `expires_at`, `max_uses`, `revoked_at`, and sliding-window rate limiting. Public previews never expose phone numbers or land documents, and invitations always grant `member` role only.
- **WebSocket Scoping:** `/ws?group_id=<id>&token=<session>` validates active group membership (`4401` / `4403`) before accepting subscriptions.
- **Tamper-Evident Receipts:** `allocation_receipts` maintains a SHA-256 hash chain (`prev_hash` -> `entry_hash`) and separates `recommended_L`, `allocated_L`, `reported_delivered_L`, and `measured_delivered_L`.

---

## 5. Quickstart (Windows PowerShell)

### Prerequisites
- Python 3.11+ (`backend\.venv` recommended), Node.js 20+, npm

### 1. Start NeerNeeti Backend (`:8005`)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --port 8005
```

### 2. Start VasudhaMithra API Gateway (`:8000`) & Upload Portal (`:3000`)
```powershell
cd vasudhamithra\services\api-gateway\src
python -m uvicorn main:app --host 127.0.0.1 --port 8000

cd ..\..\..\frontend\upload-portal
npm install
npm run dev
```

Open **`http://localhost:3000/`** (Public Landing Page -> Login -> Dashboard).

---

## 6. Verification & Test Evidence
- **Backend Pytest (`cd backend && .\.venv\Scripts\pytest.exe -q`):** **60 passed**, `0` failed, `0` skipped (`103.09s`), covering:
  - Core OR-Tools allocator, NeedScore, FairShare ledger, PowerPulse replanning, Sabha quorum, Bhoomi OCR/passbook, Soil Photo Assist.
  - Multi-farmer community borewell lifecycle, variable farmer counts (`1, 2, 6, 10, 20`), invitation expiry/revocation/rate-limiting, duplicate vote prevention (`409`), group-scoped WebSocket auth (`4401`/`4403`).
  - Independent security, SQLi, GIS polygon validation, Agri-Intelligence (`Mrida`, `Fasal`, `Ritu`, `Sahay`), and 8-thread concurrency tests (`test_final_readiness_audit.py`).
- **Frontend Production Build (`npm run build`):** Passed (`vite v8.2.2`, exit code `0`).

---

## 7. Known Limitations & Honest Scope
- **Experimental Soil Photo Assist:** Indicative Dry/Wet calibration only; does not replace laboratory soil testing or calibrated moisture sensors.
- **External Weather Fallback:** Uses Open-Meteo when reachable and falls back to clearly labelled `cache` / `sample` data when offline.
- **No Hardware Pump Control:** NeerNeeti generates schedules and decision records; farmers operate pumps manually.
- **Official Cadastral Boundaries:** Farmer-entered or OSM-derived parcel geometries are distinguished from official government cadastral surveys.
