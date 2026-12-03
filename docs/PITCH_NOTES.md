# NeerNeeti (ನೀರುನೀತಿ) — Pitch & Demo Notes

> **Team Halfwave** · Code Rush 24-Hour Hackathon · GM University, Davangere (3–4 Dec 2026)  
> **Naming note:** Say once at the start: *"NeerNeeti, which we called JalaSetu in our abstract."*

---

## 1. 4-Minute Demo Script (Exact Clicks)

1. **Hook (0:00–0:35) — Dashboard (`http://localhost:5173/`)**:
   - *"Six farmers share one borewell in Davangere. Today they use fixed turns, so a stressed paddy field waits while a fine field gets water."*
   - Point to the **24-hour Water Clock** (outer teal arcs = pump power `06:00–10:00` and `18:00–20:00`; inner sectors = each farmer's turn coloured by urgency).
2. **Observe (0:35–1:10) — Click `Field Update`**:
   - *"No sensors required. Today a farmer's hand is the sensor, and we trust it exactly as much as it deserves."*
   - Select plot **`E · Basavaraj (Maize)`**, tap **`Crumbles / Dry`**, click **`Save & refresh plan`**, then click **`View updated plan`**.
3. **Explain (1:10–1:45) — Dashboard (`WhyThisTurn` + `ಕನ್ನಡ`)**:
   - Click **`D · Savitha`** in the turn list to expand **`Why this turn.`** and update the 5-bar **NeedScore breakdown** below.
   - Click **`ಕನ್ನಡ`** in the top bar to show the full Kannada UI and `WhyThisTurn` reason. Toggle back to **`English`**.
4. **Replan (1:45–2:25) — Hero Scenario Toggle**:
   - Click **`30% less water`** in the hero.
   - Watch the **Water Clock** visibly reshape (`1,08,000 L` → `75,600 L`), `"Changed: before L → after L"` chips appear on modified cards, and **PowerPulse receipts** list below.
   - Optionally click **`Power cut to 08:30`** to show the cut gap carved out of the morning arc. Click **`Normal supply`** to return.
5. **Fairness & Simulation (2:25–3:05) — Click `Fairness Ledger`**:
   - Show the **6 Fairness pots** (Savitha at ~52% received earns a capped `+0.08` nudge, moving her ahead of Manjunath without ever ranking above a Critical crop).
   - Scroll to the **30-day Benchmark** (`Simulation, not a field result`).
6. **Approve & Share (3:05–4:00) — Click `Open Sabha mode` → `Farmer View` → `Share Card`**:
   - In **Sabha Mode**, tap **`Ramesh`**, **`Lakshmi`**, **`Geetha`**, **`Savitha`** (`4 of 6 agree` unlocks **`Confirm plan`**). Click **`Confirm plan`** to open the **Deliver** form.
   - Click **`Farmer View`** (`Confirmed by Sabha (4 / 6)`) and **`Share Card`** (**`Download PNG`** for WhatsApp).
   - Close: *"NeerNeeti recommends. The Sabha decides. It never controls pumps."*

---

## 2. Top 8 Judge Questions & Honest Short Answers

1. **Where is the AI / optimization?**  
   Explainable multi-factor NeedScore + Google OR-Tools GLOP two-stage linear programming (proportional fairness floor in Stage 1, priority-weighted allocation in Stage 2). Transparent on purpose so farmers can audit every turn.
2. **Isn't this just a standard irrigation scheduler?**  
   Single-farm tools (like ICAR Phule) schedule one farm. We allocate one scarce shared borewell across six competing farms with multi-day fairness tracking and live outage replanning.
3. **Where did the crop parameters and weights come from?**  
   They are illustrative FAO-56-style starting values, not agronomic advice. Weights are stored in SQLite settings so extension officers and farmer groups can calibrate them.
4. **Why doesn't it control the pump automatically?**  
   By design: rural borewell sharing is a social-trust problem. Autonomous valves fail or cause disputes; NeerNeeti recommends, and the Sabha confirms.
5. **What happens if there is no internet in the village?**  
   Open-Meteo weather is cached to JSON locally and falls back to a bundled Davangere sample file. All core math, OR-Tools, SQLite, and PNG export run 100% locally.
6. **Can farmers game the "Touch the soil" input?**  
   Every reading carries a data-confidence flag (`High` for <24h probe, `Medium` for <24h hand-feel, `Low` for older/missing) and is reviewed publicly in Sabha Mode.
7. **Will farmers actually use a web app?**  
   Only the group coordinator uses the dashboard/Sabha view. Farmers receive a bilingual Kannada/English **Share Card PNG** on WhatsApp — no app install needed.
8. **Is any of this claimed as proven water savings?**  
   No. All numbers shown are from sample data and a 30-day seeded simulation, never field trials.

---

## 3. Simulation Results (`backend/app/benchmark_results.json`)

> **Simulation results (30-day seeded run, `seed=42`, not a field trial).**

| Scenario | Metric | Fixed Rotation | NeerNeeti |
|---|---|---:|---:|
| **Normal** | Critical unmet (L) | 8,075,932.2 | **4,850,268.2** |
| | Fairness gap | 0.192 | **0.178** |
| | Stress plot-days (`Dr > RAW`) | **35** | 42 |
| | Water beyond need (L) | 194,810.1 | **0.0** |
| **30% Shortage** | Critical unmet (L) | 14,982,328.6 | **10,251,913.1** |
| | Fairness gap | 0.101 | **0.080** |
| | Stress plot-days (`Dr > RAW`) | **64** | 77 |
| | Water beyond need (L) | 35,232.6 | **0.0** |
| **Power Cut** | Critical unmet (L) | 11,866,066.3 | **7,751,211.9** |
| | Fairness gap | 0.200 | **0.115** |
| | Stress plot-days (`Dr > RAW`) | **52** | 62 |
| | Water beyond need (L) | 139,669.4 | **0.0** |

*Honest note:* NeerNeeti reduces critical unmet litres by 32–40%, narrows the fairness gap in all scenarios, and wastes `0 L` beyond soil need; however, under severe total water deficit it has more stress plot-days (`Dr > RAW`) than fixed rotation because Stage 1 spreads water across plots rather than refilling one plot completely each day.

---

## 4. Known Limitations
- Crop/soil parameters and NeedScore weights are illustrative starting assumptions, not agronomic advice.
- Benchmark results come from a synthetic 30-day simulation (`seed=42`), not a field trial.
- Decision support only — no pump/valve hardware control, no auth, no multi-village support.
- Hand-feel soil moisture is approximate (`Medium` confidence).
- Kannada UI and `WhyThisTurn` templates are marked `needs native review`.
- Playwright browser smoke test (`frontend/tests/demo_path.spec.ts`) is written but Playwright is not installed on this machine.
