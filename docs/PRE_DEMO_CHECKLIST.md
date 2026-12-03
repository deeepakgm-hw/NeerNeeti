# Pre-Demo Checklist

Run `.\start-demo.ps1` from the repo root, or verify these four items manually before walking up to the judges:

1. **Backend up (`8001`)**: `http://127.0.0.1:8001/api/health` returns `{"status": "ok", "service": "neerneeti"}`.
2. **Frontend up (`5173`)**: `http://localhost:5173/` loads with the Water Clock SVG and 6 turn cards (`A`–`F`).
3. **Demo data reset**: Click **Reset demo data** (or `POST /api/reset`) so Savitha (`D`) has her 14-day shortfall (`+0.08` nudge) and all 6 plots match the seeded Davangere village.
4. **Weather cached / fallback verified**: Check the banner on the Dashboard (`Weather source: live` or `cache` or `sample`) — `backend/app/sample_weather.json` guarantees offline operation even with Wi-Fi disabled.
5. **Pre-run benchmark**: `backend/app/benchmark_results.json` is present so **Fairness Ledger** shows the 30-day simulation table immediately (or click **Run benchmark** live).
