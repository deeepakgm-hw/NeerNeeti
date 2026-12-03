# NeerNeeti (ನೀರುನೀತಿ)

Decision-support tool for a six-farmer group sharing one borewell. NeerNeeti estimates plot urgency (NeedScore), allocates available water fairly (OR-Tools GLOP), fits turns into pump power windows, tracks fairness over days (FairShare Ledger), replans on outages (PowerPulse), and explains every turn in English and Kannada (WhyThisTurn). The group reviews and approves the plan in Sabha Mode. It recommends; the group decides. It never controls pumps.

> **Disclaimer:** Crop and soil parameters are illustrative starting values, not agronomic advice. Simulation results are not field data.

## Run commands (Windows PowerShell)

```powershell
# Run backend (port 8001)
.\scripts.ps1 backend

# Run frontend (port 5173, proxies /api to backend)
.\scripts.ps1 frontend

# Run backend tests
.\scripts.ps1 test
```
