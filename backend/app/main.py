"""FastAPI application and persistence endpoints for NeerNeeti."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .db import get_connection, init_db
from .engine.allocator import allocate_water
from .engine.benchmark import run_benchmark
from .engine.crops import CROPS, compute_raw_mm, compute_taw_mm
from .engine.explain import explain_turn
from .engine.ledger import (
    DeliveryRecord,
    compute_debts_and_nudges,
    compute_fairness_gap,
    compute_priority,
    compute_received_ratios,
)
from .engine.needscore import compute_needscore
from .engine.replan import replan_from_event
from .engine.scheduler import compute_supply_cap_L, schedule_turns
from .engine.soil_input import soil_input_to_depletion
from .engine.waterbalance import plot_demand_litres
from .schemas import (
    ConfirmPlanRequest,
    DeliveriesRequest,
    PlanCreateRequest,
    PlotUpdate,
    ReplanRequest,
    SettingsUpdate,
    SoilUpdateRequest,
)
from .seed import reset_database, seed_if_empty
from .weather import get_weather
from .engine.soil_photo_api import router as soil_photo_router

@asynccontextmanager
async def lifespan(_app: FastAPI):
    conn = get_connection()
    try:
        init_db(conn)
        seed_if_empty(conn)
    finally:
        conn.close()
    yield


app = FastAPI(title="NeerNeeti API", version="0.2.0", lifespan=lifespan)
app.include_router(soil_photo_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    conn = get_connection()
    init_db(conn)
    seed_if_empty(conn)
    try:
        yield conn
    finally:
        conn.close()


def _load_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
    windows = json.loads(row["windows_json"])
    return {
        "weights": {
            "M": row["weight_m"],
            "G": row["weight_g"],
            "C": row["weight_c"],
            "R": row["weight_r"],
            "T": row["weight_t"],
        },
        "nudge_cap": row["nudge_cap"],
        "pump_rate_lpm": row["pump_rate_lpm"],
        "windows": [tuple(w) for w in windows],
        "stock_L": row["stock_L"],
        "quorum": row["quorum"],
    }


def _load_deliveries(conn: sqlite3.Connection, days: int) -> list[DeliveryRecord]:
    dates = [
        r["date"]
        for r in conn.execute(
            "SELECT DISTINCT date FROM deliveries ORDER BY date DESC LIMIT ?",
            (days,),
        ).fetchall()
    ]
    if not dates:
        return []
    placeholders = ",".join("?" for _ in dates)
    rows = conn.execute(
        f"SELECT date, plot_id, requested_L, allocated_L, delivered_L FROM deliveries WHERE date IN ({placeholders})",
        dates,
    ).fetchall()
    return [
        DeliveryRecord(
            date=r["date"],
            plot_id=r["plot_id"],
            requested_L=r["requested_L"],
            allocated_L=r["allocated_L"],
            delivered_L=r["delivered_L"],
        )
        for r in rows
    ]


def _build_plan_payload(
    conn: sqlite3.Connection,
    ledger_days: int = 14,
) -> dict[str, Any]:
    settings = _load_settings(conn)
    plot_rows = conn.execute("SELECT * FROM plots ORDER BY id").fetchall()
    deliveries = _load_deliveries(conn, ledger_days)
    weather = get_weather()

    plot_ids = [r["id"] for r in plot_rows]
    ratios = compute_received_ratios(plot_ids, deliveries)
    _, nudges = compute_debts_and_nudges(ratios, nudge_cap=settings["nudge_cap"])

    demands: dict[str, float] = {}
    priorities: dict[str, float] = {}
    computed: dict[str, dict[str, Any]] = {}

    for r in plot_rows:
        pid = r["id"]
        nb = compute_needscore(
            dr_mm=r["dr_mm"],
            crop_key=r["crop_key"],
            soil_key=r["soil_key"],
            stage=r["stage"],
            et0_mm=weather["et0_today_mm"],
            rain_forecast_next_48h_mm=weather["rain_next_48h_mm"],
            days_since_last_irrigation=r["days_since_last_irrigation"],
            weights=settings["weights"],
            input_source=r["input_source"],
            reading_age_hours=r["reading_age_hours"],
        )
        d_l = plot_demand_litres(r["dr_mm"], r["area_acre"])
        nudge = nudges[pid]
        prio = compute_priority(nb.score, nudge)
        reason_en, reason_kn = explain_turn(r["crop_key"], nb, nudge, settings["weights"])

        demands[pid] = d_l
        priorities[pid] = prio
        crop = CROPS[r["crop_key"]]
        computed[pid] = {
            "id": pid,
            "farmer": r["farmer"],
            "crop_key": r["crop_key"],
            "crop_en": crop.name_en,
            "crop_kn": crop.name_kn,
            "area_acre": r["area_acre"],
            "soil_key": r["soil_key"],
            "stage": r["stage"],
            "dr_mm": round(r["dr_mm"], 2),
            "raw_mm": round(compute_raw_mm(r["crop_key"], r["soil_key"]), 2),
            "taw_mm": round(compute_taw_mm(r["crop_key"], r["soil_key"]), 2),
            "demand_L": round(d_l, 1),
            "need": round(nb.score, 3),
            "breakdown": {
                "M": round(nb.m, 3),
                "G": round(nb.g, 3),
                "C": round(nb.c, 3),
                "R": round(nb.r, 3),
                "T": round(nb.t, 3),
            },
            "tier": nb.tier,
            "nudge": round(nudge, 3),
            "priority": round(prio, 3),
            "confidence": nb.confidence,
            "reason_en": reason_en,
            "reason_kn": reason_kn,
        }

    windows = settings["windows"]
    pump_rate = settings["pump_rate_lpm"]
    stock_L = settings["stock_L"]
    window_cap_L = sum(max(0, e - s) for s, e in windows) * pump_rate
    supply_L = compute_supply_cap_L(windows, pump_rate, stock_L)

    alloc = allocate_water(demands, priorities, supply_L)
    turns = schedule_turns(alloc, priorities, windows, pump_rate)

    plot_list: list[dict[str, Any]] = []
    for pid in sorted(plot_ids, key=lambda x: (-priorities[x], x)):
        item = computed[pid]
        turn = turns[pid]
        item["litres"] = round(turn.litres, 1)
        item["slots"] = [[round(a, 1), round(b, 1)] for a, b in turn.pieces]
        plot_list.append(item)

    total_demand = sum(demands.values())
    total_alloc = sum(p["litres"] for p in plot_list)
    crit_plots = [p for p in plot_list if p["tier"] == "Critical"]
    crit_served = sum(1 for p in crit_plots if p["demand_L"] > 0 and p["litres"] / p["demand_L"] >= 0.95)
    pump_hours = round(sum(max(0, e - s) for s, e in windows) / 60.0, 1)

    return {
        "weather_source": weather["source"],
        "et0_today_mm": weather["et0_today_mm"],
        "rain_next_48h_mm": weather["rain_next_48h_mm"],
        "supply_summary": {
            "supply_L": round(supply_L, 1),
            "stock_L": round(stock_L, 1),
            "window_cap_L": round(window_cap_L, 1),
            "total_demand_L": round(total_demand, 1),
            "total_allocated_L": round(total_alloc, 1),
            "covered_pct": round(100.0 * total_alloc / total_demand, 1) if total_demand > 0 else 100.0,
            "pump_rate_lpm": pump_rate,
            "windows": [list(w) for w in windows],
            "pump_hours": pump_hours,
            "fairness_gap_pct": round(compute_fairness_gap(ratios) * 100.0, 1),
            "critical_served": crit_served,
            "critical_total": len(crit_plots),
        },
        "plots": plot_list,
        "receipts": [],
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "service": "neerneeti"}


@app.get("/api/village")
def get_village(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    plots = [dict(r) for r in conn.execute("SELECT * FROM plots ORDER BY id").fetchall()]
    settings = _load_settings(conn)
    latest_plan = conn.execute(
        "SELECT id, status, created_at FROM plans ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return {
        "plots": plots,
        "settings": settings,
        "latest_plan": dict(latest_plan) if latest_plan else None,
        "disclaimer": "Sample data. Crop and soil parameters are illustrative starting values, not agronomic advice.",
    }


@app.put("/api/plots/{plot_id}")
def update_plot(
    plot_id: str,
    body: PlotUpdate,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    existing = conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Plot not found")

    updates = body.model_dump(exclude_none=True)
    if not updates:
        return dict(existing)

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    conn.execute(
        f"UPDATE plots SET {set_clause} WHERE id = ?",
        (*updates.values(), plot_id),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone()
    return dict(row)


@app.put("/api/settings")
def update_settings(
    body: SettingsUpdate,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    updates = body.model_dump(exclude_none=True)
    if "windows" in updates:
        updates["windows_json"] = json.dumps(updates.pop("windows"))
    if updates:
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(f"UPDATE settings SET {set_clause} WHERE id = 1", tuple(updates.values()))
        conn.commit()
    return _load_settings(conn)


@app.get("/api/weather")
def weather_endpoint() -> dict[str, Any]:
    return get_weather()


@app.post("/api/plan")
def create_plan(
    body: PlanCreateRequest | None = None,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    ledger_days = body.ledger_days if body else 14
    payload = _build_plan_payload(conn, ledger_days=ledger_days)
    now_iso = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO plans (status, json, created_at) VALUES (?, ?, ?)",
        ("draft", json.dumps(payload), now_iso),
    )
    conn.commit()
    plan_id = cur.lastrowid
    return {"id": plan_id, "status": "draft", "created_at": now_iso, **payload}


@app.get("/api/plan/{plan_id}")
def get_plan(plan_id: int, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Plan not found")
    payload = json.loads(row["json"])
    votes = [
        dict(v)
        for v in conn.execute("SELECT plot_id, vote, concern, updated_at FROM votes WHERE plan_id = ?", (plan_id,)).fetchall()
    ]
    settings = _load_settings(conn)
    agree_count = sum(1 for v in votes if v["vote"] == "agree")
    return {
        "id": row["id"],
        "status": row["status"],
        "created_at": row["created_at"],
        "quorum": settings["quorum"],
        "agree_count": agree_count,
        "votes": votes,
        **payload,
    }


@app.post("/api/plan/{plan_id}/replan")
def replan(
    plan_id: int,
    body: ReplanRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Plan not found")
    payload = json.loads(row["json"])
    settings = _load_settings(conn)

    res = replan_from_event(
        plots_data=payload["plots"],
        power_windows=settings["windows"],
        pump_rate_lpm=settings["pump_rate_lpm"],
        stock_L=settings["stock_L"],
        event_type=body.type,
        params=body.params,
        at_time_min=body.at_time_min,
    )

    new_payload = dict(payload)
    new_payload["plots"] = res["plots"]
    new_payload["receipts"] = res["receipts"]
    new_payload["replan_event"] = res["event"]
    total_alloc = sum(p["litres"] for p in res["plots"])
    total_demand = new_payload["supply_summary"]["total_demand_L"]
    active_windows = res["active_windows"]
    new_summary = dict(new_payload["supply_summary"])
    new_summary["supply_L"] = round(res["delivered_before_total_L"] + res["remaining_supply_L"], 1)
    new_summary["total_allocated_L"] = round(total_alloc, 1)
    new_summary["covered_pct"] = round(100.0 * total_alloc / total_demand, 1) if total_demand > 0 else 100.0
    new_summary["windows"] = [list(w) for w in active_windows]
    new_summary["pump_hours"] = round(sum(max(0, e - s) for s, e in active_windows) / 60.0, 1)
    new_summary["effective_pump_rate_lpm"] = res["effective_pump_rate_lpm"]
    new_payload["supply_summary"] = new_summary

    now_iso = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO plans (status, json, created_at) VALUES (?, ?, ?)",
        ("draft", json.dumps(new_payload), now_iso),
    )
    conn.commit()
    return {"id": cur.lastrowid, "status": "draft", "created_at": now_iso, **new_payload}


@app.post("/api/plan/{plan_id}/confirm")
def confirm_plan(
    plan_id: int,
    body: ConfirmPlanRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Plan not found")

    settings = _load_settings(conn)
    quorum = settings["quorum"]
    now_iso = datetime.now(timezone.utc).isoformat()

    for v in body.votes:
        conn.execute(
            """
            INSERT INTO votes (plan_id, plot_id, vote, concern, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(plan_id, plot_id) DO UPDATE SET
                vote = excluded.vote,
                concern = excluded.concern,
                updated_at = excluded.updated_at
            """,
            (plan_id, v.plot_id, v.vote, v.concern, now_iso),
        )
    conn.commit()

    agree_count = conn.execute(
        "SELECT COUNT(*) FROM votes WHERE plan_id = ? AND vote = 'agree'",
        (plan_id,),
    ).fetchone()[0]

    if agree_count < quorum:
        raise HTTPException(
            status_code=400,
            detail=f"Quorum not met: {agree_count} of {quorum} agrees required",
        )

    conn.execute("UPDATE plans SET status = 'confirmed' WHERE id = ?", (plan_id,))
    conn.commit()
    return get_plan(plan_id, conn)


@app.post("/api/deliveries")
def log_deliveries(
    body: DeliveriesRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    date_str = body.date or datetime.now(timezone.utc).date().isoformat()
    for item in body.items:
        conn.execute(
            """
            INSERT INTO deliveries (date, plot_id, requested_L, allocated_L, delivered_L, note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (date_str, item.plot_id, item.requested_L, item.allocated_L, item.delivered_L, item.note),
        )
    conn.commit()
    return {"status": "ok", "logged": len(body.items), "date": date_str}


@app.get("/api/ledger")
def get_ledger(
    days: int = Query(default=14),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    if days not in (7, 14):
        raise HTTPException(status_code=422, detail="days must be 7 or 14")
    settings = _load_settings(conn)
    plot_rows = conn.execute("SELECT id, farmer, crop_key FROM plots ORDER BY id").fetchall()
    plot_ids = [r["id"] for r in plot_rows]
    deliveries = _load_deliveries(conn, days)

    ratios = compute_received_ratios(plot_ids, deliveries)
    debts, nudges = compute_debts_and_nudges(ratios, nudge_cap=settings["nudge_cap"])

    by_date: dict[str, dict[str, float]] = {}
    for rec in deliveries:
        by_date.setdefault(rec.date, {})
        by_date[rec.date][rec.plot_id] = (
            rec.delivered_L / rec.requested_L if rec.requested_L > 0 else 1.0
        )

    daily_strip = [
        {"date": d, "ratios": {pid: round(by_date[d].get(pid, 1.0), 3) for pid in plot_ids}}
        for d in sorted(by_date.keys())
    ]

    log_rows = conn.execute(
        "SELECT date, plot_id, requested_L, allocated_L, delivered_L, note FROM deliveries ORDER BY date DESC, plot_id ASC LIMIT 84"
    ).fetchall()

    pots = [
        {
            "plot_id": r["id"],
            "farmer": r["farmer"],
            "crop_key": r["crop_key"],
            "received_ratio": round(ratios[r["id"]], 3),
            "debt": round(debts[r["id"]], 3),
            "nudge": round(nudges[r["id"]], 3),
        }
        for r in plot_rows
    ]

    return {
        "days": days,
        "nudge_cap": settings["nudge_cap"],
        "fairness_gap": round(compute_fairness_gap(ratios), 3),
        "pots": pots,
        "daily_strip": daily_strip,
        "deliveries": [dict(r) for r in log_rows],
    }


@app.post("/api/soil-update")
def soil_update(
    body: SoilUpdateRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    plot = conn.execute("SELECT * FROM plots WHERE id = ?", (body.plot_id,)).fetchone()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    try:
        dr_mm, input_source, confidence = soil_input_to_depletion(
            crop_key=plot["crop_key"],
            soil_key=plot["soil_key"],
            choice=body.choice,
            probe_moisture_pct=body.probe_moisture_pct,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        UPDATE plots
        SET dr_mm = ?, input_source = ?, reading_age_hours = 0.0, updated_at = ?
        WHERE id = ?
        """,
        (dr_mm, input_source, now_iso, body.plot_id),
    )
    conn.execute(
        """
        INSERT INTO soil_updates (plot_id, choice, probe_pct, dr_mm, confidence, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (body.plot_id, body.choice, body.probe_moisture_pct, dr_mm, confidence, now_iso),
    )
    conn.commit()
    return {
        "plot_id": body.plot_id,
        "dr_mm": round(dr_mm, 2),
        "input_source": input_source,
        "confidence": confidence,
    }


BENCHMARK_PATH = Path(__file__).with_name("benchmark_results.json")


@app.get("/api/benchmark")
def get_benchmark() -> dict[str, Any]:
    if not BENCHMARK_PATH.exists():
        return {"status": "not_run", "results": None}
    data = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    return {"status": "ready", "results": data}


@app.post("/api/benchmark/run")
def run_benchmark_endpoint() -> dict[str, Any]:
    data = run_benchmark(days=30, seed=42, output_path=BENCHMARK_PATH)
    return {"status": "ready", "results": data}


@app.post("/api/reset")
def reset_demo(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, str]:
    reset_database(conn)
    return {"status": "reset"}
