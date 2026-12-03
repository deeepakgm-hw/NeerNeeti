# VasudhaMithra

> **Team Halfwave** · Code Rush 24-Hour Hackathon (GM University, Davangere · 3–4 Dec 2026) · AI for Agriculture & Smart Farming  
> *(Formerly called **JalaSetu** in our Phase 1 abstract.)*

## What it is
Six farmers share one borewell. Today they use fixed turns. **NeerNeeti** is a decision-support tool for the farmer group's coordinator:
- **NeedScore**: estimates each plot's urgency from soil moisture depletion, crop stage sensitivity, crop water demand (ETc), 48-hour rain forecast, and days since last irrigation, with a data-confidence flag (`High` / `Medium` / `Low`).
- **Two-stage OR-Tools GLOP Allocator & Scheduler**: splits available water fairly and schedules turns into pump power windows.
- **FairShare Ledger**: tracks requested vs. delivered water over 7 or 14 days and applies a small, capped nudge (never ranking a non-critical plot above a Critical plot).
- **PowerPulse Replanner**: replans remaining water and windows on shortages, power cuts, or pump derates, emitting before/after receipts.
- **WhyThisTurn**: explains every turn in English and Kannada (`needs native review`).
- **Sabha Mode**: group review with 4-of-6 quorum voting, concern logging, and delivery logging.
- **Land Map ("Jala-Naksha" / ಜಲನಕ್ಷೆ)**: interactive Leaflet map showing the shared borewell, 6 tier-coloured plot polygons, animated channel flow along the 24-hour time slider, `"Far from borewell"` distance flags, `"Set borewell here"` relocation, `"Draw field"` bonus tool, and an automatic offline CSS-grid fallback when OpenStreetMap tiles are unavailable.
- **Soil Photo Assist**: optional visual moisture estimation from root-zone photos (calibrated image analysis, Tier A). Suggests Dry/Moist/Wet with confidence; coordinator confirms or overrides. Photos stay on this machine, EXIF stripped.
- **Perennial Lifeline**: lets the group set an illustrative minimum water share for perennial crops; the Dashboard shows the resulting allocation.
- **Farmer login and live sync**: supports local farmer/coordinator sessions, farmer onboarding, and real-time updates across connected clients.

## Clone and install (Windows PowerShell)

Prerequisites: Python with `venv` and `pip`, Node.js, npm, and Git.

```powershell
git clone https://github.com/deeepakgm-hw/NeerNeeti.git
cd NeerNeeti

python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

cd frontend
npm install
cd ..
```

## How to run (Windows PowerShell)

Open two PowerShell windows at the repository root. Start the backend in the first window and leave it running:

```powershell
.\scripts.ps1 backend
```

In the second window, start the frontend:

```powershell
.\scripts.ps1 frontend
```

Open [http://localhost:5173](http://localhost:5173). To verify both services are responding, run:

```powershell
Invoke-RestMethod http://localhost:8001/api/health
Invoke-WebRequest http://localhost:5173/ | Select-Object -ExpandProperty StatusCode
```

Run the backend tests from another PowerShell window at the repository root:

```powershell
.\scripts.ps1 test
```

## Demo path
1. Open `http://localhost:5173/` (Dashboard) — inspect the 24h **Water Clock**, stat tiles, and turn list.
2. Open **Field Update**, select a plot (e.g. `E Basavaraj`), tap **Crumbles / Dry**, and click **Save & refresh plan** — watch the plan update.
3. Return to **Dashboard**, click a plot to expand its **WhyThisTurn** card and **NeedScore breakdown**, and toggle **EN / ಕನ್ನಡ**.
4. Click **30% less water** in the hero — watch the Water Clock reshape, `"Changed:"` chips appear, and **PowerPulse receipts** render.
5. Open **Fairness Ledger** — inspect the 6 **Fairness pots**, 14-day strip, nudge cap selector, and **30-day Benchmark** (`Simulation, not a field result`).
6. Open **Sabha Mode** — collect 4 **Agrees**, click **Confirm plan**, and view the **Deliver** form.
7. Open **Farmer View** (confirmed status) and **Share Card** (download PNG).
8. Click **Reset demo data** anytime to restore the seeded Davangere village.
9. Open **About & Limits** to review the tool's assumptions and limitations.

## Honest limits
- **Illustrative parameters**: Crop (`kc`, `p`, `root_m`, sensitivity), soil (`FC`, `WP`), and NeedScore weights are illustrative starting assumptions, **not agronomic advice**.
- **Simulation, not field data**: Benchmark metrics come from a 30-day deterministic simulation (`seed=42`). We do not claim proven field water savings.
- **Decision support only**: NeerNeeti recommends; the farmer group decides. It never controls pumps.
- **Hand-feel approximation**: Touch-the-soil readings are approximate (`Medium` confidence).
- **Kannada translations**: Marked `needs native review`.

## Related work & credits
We found no direct equivalent of this combination, and acknowledge the related work we build upon:
- **ICAR Phule Irrigation Scheduler** (single-farm crop-aware scheduling)
- **E-PAVAS (Maharashtra)** (water user association quotas, schedules, and complaints)
- **Warabandi rotation** (fixed turn-based shared irrigation)
- **FAO / USDA / ACIAR feel-and-appearance guides** (low-cost hand-feel soil moisture estimation)
- **Open-Meteo** (free daily `et0_fao_evapotranspiration` and `precipitation_sum` forecast, cached locally with bundled sample fallback)
