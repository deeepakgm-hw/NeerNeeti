"""FastAPI application and persistence endpoints for NeerNeeti."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import statistics
from typing import Any, Literal

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware

from .auth import (
    SESSION_COOKIE_NAME,
    create_session,
    delete_session,
    extract_token,
    get_session_user,
    hash_pin,
    is_demo_mode,
    require_coordinator,
    require_plot_actor,
    verify_pin,
)
from .db import get_connection, init_db
from .engine.allocator import allocate_water
from .engine.benchmark import run_benchmark
from .engine.conveyance import compute_conveyance_factor
from .engine.crops import CROPS, SOILS, STAGES, compute_raw_mm, compute_taw_mm
from .engine.explain import explain_turn
from .engine.geo import (
    centroid_lnglat,
    haversine_m,
    polygon_area_m2,
    translate_ring,
    validate_polygon,
)
from .engine.ledger import (
    DeliveryRecord,
    compute_debts_and_nudges,
    compute_fairness_gap,
    compute_priority,
    compute_received_ratios,
)
from .engine.needscore import compute_needscore
from .engine.passbook import GENESIS_HASH, compute_delivery_hash, verify_hash_chain
from .engine.quorum import compute_quorum
from .engine.replan import replan_from_event
from .engine.scheduler import compute_supply_cap_L, schedule_turns
from .engine.soil_input import soil_input_to_depletion
from .engine.waterbalance import plot_demand_litres
from .schemas import (
    BorewellUpdateRequest,
    ConfirmPlanRequest,
    DeliveriesRequest,
    DemoSwitchRequest,
    FarmerStatusRequest,
    FarmerUpdateRequest,
    LoginRequest,
    PlanCreateRequest,
    PlotCreateRequest,
    PlotUpdate,
    PolygonUpdateRequest,
    ReplanRequest,
    SettingsUpdate,
    SingleVoteRequest,
    SoilUpdateRequest,
)
from .seed import reset_database, seed_if_empty
from .weather import get_weather
from .bhoomi.router import router as bhoomi_router
from .engine.soil_photo_api import router as soil_photo_router
from .groups_router import router as groups_router
from .agri_intel_router import router as agri_intel_router
from .ws import build_event, get_event_version, next_event_version, ws_manager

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
app.include_router(bhoomi_router)
app.include_router(groups_router)
app.include_router(agri_intel_router)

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


def _emit_event(
    background_tasks: BackgroundTasks | None,
    conn: sqlite3.Connection,
    event_type: str,
    entity_id: str,
    payload: dict[str, Any] | None = None,
) -> int:
    """Persist monotonic event_version after commit and schedule WS broadcast."""
    version = next_event_version(conn)
    if background_tasks is not None:
        evt = build_event(event_type, entity_id, version, payload)
        background_tasks.add_task(ws_manager.broadcast, evt)
    return version


def _median_active_distance(conn: sqlite3.Connection) -> float:
    """Return median distance_m of active mapped plots, or 0.0 if none exist."""
    rows = conn.execute(
        "SELECT distance_m FROM plots WHERE status = 'active' AND distance_m IS NOT NULL AND geometry IS NOT NULL"
    ).fetchall()
    vals = [float(r["distance_m"]) for r in rows]
    return round(float(statistics.median(vals)), 1) if vals else 0.0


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
        "tail_end_shield": bool(row["tail_end_shield"]) if "tail_end_shield" in row.keys() else False,
        "lifeline_pct": float(row["lifeline_pct"]) if "lifeline_pct" in row.keys() else 0.0,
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
    plot_rows = conn.execute("SELECT * FROM plots WHERE status = 'active' ORDER BY id").fetchall()
    deliveries = _load_deliveries(conn, ledger_days)
    weather = get_weather()

    plot_ids = [r["id"] for r in plot_rows]
    ratios = compute_received_ratios(plot_ids, deliveries)
    # New farmers with zero delivery history start at neutral village median ratio
    # so they do not artificially jump ahead of drought-stressed existing plots.
    delivered_ids = {rec.plot_id for rec in deliveries}
    if delivered_ids:
        median_ratio = float(statistics.median([ratios[pid] for pid in plot_ids if pid in delivered_ids] or [1.0]))
        for pid in plot_ids:
            if pid not in delivered_ids:
                ratios[pid] = median_ratio
    _, nudges = compute_debts_and_nudges(ratios, nudge_cap=settings["nudge_cap"])
    median_dist = _median_active_distance(conn)

    demands: dict[str, float] = {}
    min_allocations: dict[str, float] = {}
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
        dist_m = float(r["distance_m"]) if r["distance_m"] is not None else median_dist
        conv_type = r["conveyance_type"] or "channel"
        loss_frac, deliv_factor = compute_conveyance_factor(
            dist_m, conv_type, enabled=settings["tail_end_shield"]
        )
        pump_demand_l = d_l / deliv_factor if deliv_factor > 0 else d_l
        nudge = nudges[pid]
        prio = compute_priority(nb.score, nudge)
        reason_en, reason_kn = explain_turn(r["crop_key"], nb, nudge, settings["weights"])

        demands[pid] = pump_demand_l
        priorities[pid] = prio
        crop = CROPS[r["crop_key"]]
        lifeline_min = (
            pump_demand_l * settings["lifeline_pct"]
            if crop.is_perennial and settings["lifeline_pct"] > 0.0
            else 0.0
        )
        min_allocations[pid] = lifeline_min
        computed[pid] = {
            "id": pid,
            "farmer": r["farmer"],
            "crop_key": r["crop_key"],
            "crop_en": crop.name_en,
            "crop_kn": crop.name_kn,
            "is_perennial": crop.is_perennial,
            "lifeline_min_L": round(lifeline_min, 1),
            "area_acre": r["area_acre"],
            "soil_key": r["soil_key"],
            "stage": r["stage"],
            "dr_mm": round(r["dr_mm"], 2),
            "raw_mm": round(compute_raw_mm(r["crop_key"], r["soil_key"]), 2),
            "taw_mm": round(compute_taw_mm(r["crop_key"], r["soil_key"]), 2),
            "demand_L": round(d_l, 1),
            "pump_demand_L": round(pump_demand_l, 1),
            "distance_m": round(dist_m, 1),
            "conveyance_type": conv_type,
            "delivery_factor": deliv_factor,
            "loss_fraction": loss_frac,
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

    alloc = allocate_water(demands, priorities, supply_L, min_allocations_L=min_allocations)
    turns = schedule_turns(alloc, priorities, windows, pump_rate)

    plot_list: list[dict[str, Any]] = []
    for pid in sorted(plot_ids, key=lambda x: (-priorities[x], x)):
        item = computed[pid]
        turn = turns[pid]
        item["litres"] = round(turn.litres, 1)
        item["field_litres"] = round(turn.litres * item["delivery_factor"], 1)
        item["conveyance_loss_L"] = round(turn.litres - item["field_litres"], 1)
        item["slots"] = [[round(a, 1), round(b, 1)] for a, b in turn.pieces]
        plot_list.append(item)

    total_demand = sum(demands.values())
    total_alloc = sum(p["litres"] for p in plot_list)
    crit_plots = [p for p in plot_list if p["tier"] == "Critical"]
    crit_served = sum(1 for p in crit_plots if p["demand_L"] > 0 and p["litres"] / p["demand_L"] >= 0.95)
    pump_hours = round(sum(max(0, e - s) for s, e in windows) / 60.0, 1)

    quorum = compute_quorum(len(plot_ids))
    return {
        "weather_source": weather["source"],
        "et0_today_mm": weather["et0_today_mm"],
        "rain_next_48h_mm": weather["rain_next_48h_mm"],
        "quorum": quorum,
        "participant_ids": plot_ids,
        "tail_end_shield": settings["tail_end_shield"],
        "lifeline_pct": settings["lifeline_pct"],
        "weights": settings["weights"],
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


@app.get("/")
def root_status() -> dict[str, str]:
    """Return service metadata on root path."""
    return {"status": "ok", "service": "neerneeti", "docs": "/docs"}


@app.get("/health")
@app.get("/api/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "service": "neerneeti"}


@app.get("/favicon.ico")
def favicon() -> Response:
    """Avoid 404 noise when browsers request /favicon.ico from the API origin."""
    return Response(status_code=204)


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
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
    updates = body.model_dump(exclude_none=True)
    if "windows" in updates:
        updates["windows_json"] = json.dumps(updates.pop("windows"))
    if "tail_end_shield" in updates:
        updates["tail_end_shield"] = 1 if updates["tail_end_shield"] else 0
    if updates:
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(f"UPDATE settings SET {set_clause} WHERE id = 1", tuple(updates.values()))
        conn.commit()
        _emit_event(background_tasks, conn, "settings.updated", "settings:1", {"keys": list(updates.keys())})
    return _load_settings(conn)


@app.get("/api/weather")
def weather_endpoint() -> dict[str, Any]:
    return get_weather()


@app.post("/api/plan")
def create_plan(
    background_tasks: BackgroundTasks,
    body: PlanCreateRequest | None = None,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    ledger_days = body.ledger_days if body else 14
    payload = _build_plan_payload(conn, ledger_days=ledger_days)
    participant_ids = payload.get("participant_ids") or [p["id"] for p in payload["plots"]]
    quorum_req = int(payload.get("quorum") or compute_quorum(len(participant_ids)))
    now_iso = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        """
        INSERT INTO plans (status, json, created_at, participant_ids_json, quorum_required)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("draft", json.dumps(payload), now_iso, json.dumps(participant_ids), quorum_req),
    )
    conn.commit()
    plan_id = cur.lastrowid
    _emit_event(background_tasks, conn, "sabha.created", f"plan:{plan_id}", {"plan_id": plan_id})
    return {"id": plan_id, "status": "draft", "created_at": now_iso, **payload}


@app.get("/api/plan/{plan_id}")
def get_plan(plan_id: int, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Plan not found")
    payload = json.loads(row["json"])
    participant_ids = (
        json.loads(row["participant_ids_json"])
        if row["participant_ids_json"]
        else [p["id"] for p in payload.get("plots", [])]
    )
    quorum_req = (
        int(row["quorum_required"])
        if row["quorum_required"] is not None
        else compute_quorum(len(participant_ids))
    )
    votes = [
        dict(v)
        for v in conn.execute("SELECT plot_id, vote, concern, updated_at FROM votes WHERE plan_id = ?", (plan_id,)).fetchall()
    ]
    participant_set = set(participant_ids)
    agree_count = sum(1 for v in votes if v["vote"] == "agree" and v["plot_id"] in participant_set)
    return {
        "id": row["id"],
        "status": row["status"],
        "created_at": row["created_at"],
        "agree_count": agree_count,
        "votes": votes,
        **payload,
        "quorum": quorum_req,
        "participant_ids": participant_ids,
    }


@app.post("/api/plan/{plan_id}/replan")
def replan(
    plan_id: int,
    body: ReplanRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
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

    participant_ids = new_payload.get("participant_ids") or [p["id"] for p in new_payload["plots"]]
    quorum_req = int(new_payload.get("quorum") or compute_quorum(len(participant_ids)))
    now_iso = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        """
        INSERT INTO plans (status, json, created_at, participant_ids_json, quorum_required)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("draft", json.dumps(new_payload), now_iso, json.dumps(participant_ids), quorum_req),
    )
    conn.commit()
    new_plan_id = cur.lastrowid
    _emit_event(
        background_tasks,
        conn,
        "allocation.replanned",
        f"plan:{new_plan_id}",
        {"plan_id": new_plan_id, "event_type": body.type},
    )
    return {"id": new_plan_id, "status": "draft", "created_at": now_iso, **new_payload}


@app.post("/api/plan/{plan_id}/vote")
def submit_single_vote(
    plan_id: int,
    body: SingleVoteRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_plot_actor(conn, token, body.plot_id)
    row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Plan not found")
    payload = json.loads(row["json"])
    participant_ids = (
        json.loads(row["participant_ids_json"])
        if row["participant_ids_json"]
        else [p["id"] for p in payload.get("plots", [])]
    )
    if body.plot_id not in participant_ids:
        raise HTTPException(status_code=422, detail="Plot is not an eligible participant in this Sabha session")

    quorum_req = (
        int(row["quorum_required"])
        if row["quorum_required"] is not None
        else compute_quorum(len(participant_ids))
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO votes (plan_id, plot_id, vote, concern, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(plan_id, plot_id) DO UPDATE SET
            vote = excluded.vote,
            concern = excluded.concern,
            updated_at = excluded.updated_at
        """,
        (plan_id, body.plot_id, body.vote, body.concern, now_iso),
    )
    conn.commit()

    votes = [
        dict(v)
        for v in conn.execute("SELECT plot_id, vote, concern, updated_at FROM votes WHERE plan_id = ?", (plan_id,)).fetchall()
    ]
    participant_set = set(participant_ids)
    agree_count = sum(1 for v in votes if v["vote"] == "agree" and v["plot_id"] in participant_set)
    _emit_event(
        background_tasks,
        conn,
        "sabha.vote_submitted",
        f"plan:{plan_id}",
        {
            "plan_id": plan_id,
            "plot_id": body.plot_id,
            "vote": body.vote,
            "agree_count": agree_count,
            "quorum": quorum_req,
        },
    )
    if agree_count >= quorum_req:
        _emit_event(
            background_tasks,
            conn,
            "sabha.quorum_reached",
            f"plan:{plan_id}",
            {"plan_id": plan_id, "agree_count": agree_count, "quorum": quorum_req},
        )
    return {
        "plan_id": plan_id,
        "agree_count": agree_count,
        "quorum": quorum_req,
        "quorum_reached": agree_count >= quorum_req,
        "votes": votes,
    }


@app.post("/api/plan/{plan_id}/confirm")
def confirm_plan(
    plan_id: int,
    body: ConfirmPlanRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
    row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Plan not found")

    payload = json.loads(row["json"])
    participant_ids = (
        json.loads(row["participant_ids_json"])
        if row["participant_ids_json"]
        else [p["id"] for p in payload.get("plots", [])]
    )
    participant_set = set(participant_ids)
    quorum = (
        int(row["quorum_required"])
        if row["quorum_required"] is not None
        else compute_quorum(len(participant_ids))
    )
    now_iso = datetime.now(timezone.utc).isoformat()

    for v in body.votes:
        if v.plot_id not in participant_set:
            continue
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

    votes_rows = conn.execute(
        "SELECT plot_id FROM votes WHERE plan_id = ? AND vote = 'agree'",
        (plan_id,),
    ).fetchall()
    agree_count = sum(1 for r in votes_rows if r["plot_id"] in participant_set)

    if quorum <= 0 or agree_count < quorum:
        raise HTTPException(
            status_code=400,
            detail=f"Quorum not met: {agree_count} of {quorum} agrees required",
        )

    conn.execute("UPDATE plans SET status = 'confirmed' WHERE id = ?", (plan_id,))
    conn.commit()
    _emit_event(
        background_tasks,
        conn,
        "sabha.decision_confirmed",
        f"plan:{plan_id}",
        {"plan_id": plan_id, "agree_count": agree_count, "quorum": quorum},
    )
    return get_plan(plan_id, conn)


@app.post("/api/deliveries")
def log_deliveries(
    body: DeliveriesRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
    date_str = body.date or datetime.now(timezone.utc).date().isoformat()
    last_row = conn.execute(
        "SELECT entry_hash FROM deliveries ORDER BY id DESC LIMIT 1"
    ).fetchone()
    prev_hash = str(last_row["entry_hash"]) if last_row and last_row["entry_hash"] else GENESIS_HASH

    for item in body.items:
        entry_hash = compute_delivery_hash(
            prev_hash=prev_hash,
            date=date_str,
            plot_id=item.plot_id,
            requested_L=item.requested_L,
            allocated_L=item.allocated_L,
            delivered_L=item.delivered_L,
            note=item.note,
        )
        conn.execute(
            """
            INSERT INTO deliveries (date, plot_id, requested_L, allocated_L, delivered_L, note, prev_hash, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                date_str,
                item.plot_id,
                item.requested_L,
                item.allocated_L,
                item.delivered_L,
                item.note,
                prev_hash,
                entry_hash,
            ),
        )
        prev_hash = entry_hash
    conn.commit()
    _emit_event(
        background_tasks,
        conn,
        "passbook.receipt_created",
        f"deliveries:{date_str}",
        {"date": date_str, "logged": len(body.items)},
    )
    return {"status": "ok", "logged": len(body.items), "date": date_str, "latest_hash": prev_hash}


@app.get("/api/passbook/verify")
def verify_passbook(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    rows = [
        dict(r)
        for r in conn.execute("SELECT * FROM deliveries ORDER BY id ASC").fetchall()
    ]
    return verify_hash_chain(rows)


@app.post("/api/passbook/tamper-demo")
def tamper_demo_passbook(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    """DEMO-ONLY endpoint: alter one historical delivery without updating its hash."""
    target = conn.execute(
        "SELECT id, plot_id, delivered_L FROM deliveries ORDER BY id DESC LIMIT 1 OFFSET 5"
    ).fetchone()
    if not target:
        target = conn.execute(
            "SELECT id, plot_id, delivered_L FROM deliveries ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if not target:
        raise HTTPException(status_code=404, detail="No deliveries to tamper")

    new_val = float(target["delivered_L"]) + 2500.0
    conn.execute(
        "UPDATE deliveries SET delivered_L = ?, note = 'DEMO TAMPERED' WHERE id = ?",
        (new_val, target["id"]),
    )
    conn.commit()
    return {"status": "tampered_demo_only", "row_id": target["id"], "plot_id": target["plot_id"]}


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
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_plot_actor(conn, token, body.plot_id)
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
    _emit_event(
        background_tasks,
        conn,
        "field.update_submitted",
        f"plot:{body.plot_id}",
        {"plot_id": body.plot_id, "dr_mm": round(dr_mm, 2), "confidence": confidence},
    )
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


def _extract_ring(geometry: dict[str, Any]) -> list[Any]:
    if not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
        raise HTTPException(status_code=422, detail="Geometry must be a GeoJSON Polygon.")
    coords = geometry.get("coordinates")
    if not isinstance(coords, list) or len(coords) == 0 or not isinstance(coords[0], list):
        raise HTTPException(status_code=422, detail="Polygon coordinates must be a non-empty ring list.")
    return coords[0]


def _build_map_payload(conn: sqlite3.Connection) -> dict[str, Any]:
    s_row = conn.execute(
        "SELECT borewell_lat, borewell_lng, borewell_label FROM settings WHERE id = 1"
    ).fetchone()
    b_lat = float(s_row["borewell_lat"])
    b_lng = float(s_row["borewell_lng"])
    b_label = str(s_row["borewell_label"])

    rows = conn.execute("SELECT * FROM plots WHERE status = 'active' ORDER BY id").fetchall()
    distances = sorted(
        [(float(r["distance_m"]), r["id"]) for r in rows if r["distance_m"] is not None],
        key=lambda x: (-x[0], x[1]),
    )
    far_ids = {pid for _, pid in distances[:2]}

    min_lat, max_lat = b_lat, b_lat
    min_lng, max_lng = b_lng, b_lng
    plots_out: list[dict[str, Any]] = []

    for r in rows:
        geom = json.loads(r["geometry"]) if r["geometry"] else None
        if geom and geom.get("coordinates"):
            for lng, lat in geom["coordinates"][0]:
                min_lat = min(min_lat, lat)
                max_lat = max(max_lat, lat)
                min_lng = min(min_lng, lng)
                max_lng = max(max_lng, lng)
        crop = CROPS[r["crop_key"]]
        unmapped = geom is None
        plots_out.append(
            {
                "id": r["id"],
                "farmer_id": r["farmer_id"],
                "farmer": r["farmer"],
                "crop": r["crop_key"],
                "crop_en": crop.name_en,
                "crop_kn": crop.name_kn,
                "stage": r["stage"],
                "area_acre": round(float(r["area_acre"]), 3),
                "geometry": geom,
                "unmapped": unmapped,
                "centroid": (
                    {
                        "lat": round(float(r["centroid_lat"]), 7),
                        "lng": round(float(r["centroid_lng"]), 7),
                    }
                    if r["centroid_lat"] is not None and r["centroid_lng"] is not None
                    else None
                ),
                "distance_m": round(float(r["distance_m"]), 1) if r["distance_m"] is not None else None,
                "distance_source": r["distance_source"] or "geometry",
                "conveyance_type": r["conveyance_type"] or "channel",
                "geometry_source": r["geometry_source"] or ("unmapped" if unmapped else "seed"),
                "far_from_borewell": r["id"] in far_ids,
            }
        )

    return {
        "borewell": {"lat": b_lat, "lng": b_lng, "label": b_label},
        "plots": plots_out,
        "bounds": [[min_lat, min_lng], [max_lat, max_lng]],
    }


@app.get("/api/map")
def get_map(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return _build_map_payload(conn)


@app.put("/api/borewell")
def update_borewell(
    body: BorewellUpdateRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
    s_row = conn.execute(
        "SELECT borewell_lat, borewell_lng, borewell_label FROM settings WHERE id = 1"
    ).fetchone()
    old_lat = float(s_row["borewell_lat"])
    old_lng = float(s_row["borewell_lng"])
    d_lat = body.lat - old_lat
    d_lng = body.lng - old_lng
    new_label = body.label if body.label is not None else s_row["borewell_label"]

    conn.execute(
        "UPDATE settings SET borewell_lat = ?, borewell_lng = ?, borewell_label = ? WHERE id = 1",
        (body.lat, body.lng, new_label),
    )

    rows = conn.execute("SELECT id, geometry, geometry_source FROM plots").fetchall()
    for r in rows:
        if not r["geometry"]:
            continue
        geom = json.loads(r["geometry"])
        ring = geom["coordinates"][0]
        if (r["geometry_source"] or "seed") == "seed":
            ring = translate_ring(ring, d_lat, d_lng)
            geom["coordinates"] = [ring]
        c_lng, c_lat = centroid_lnglat(ring)
        dist_m = round(haversine_m(body.lat, body.lng, c_lat, c_lng), 1)
        conn.execute(
            """
            UPDATE plots
            SET geometry = ?, centroid_lat = ?, centroid_lng = ?, distance_m = ?
            WHERE id = ?
            """,
            (json.dumps(geom), c_lat, c_lng, dist_m, r["id"]),
        )
    conn.commit()
    _emit_event(background_tasks, conn, "borewell.updated", "settings:1", {"lat": body.lat, "lng": body.lng})
    return _build_map_payload(conn)


@app.post("/api/plots/{plot_id}/polygon")
def update_plot_polygon(
    plot_id: str,
    body: PolygonUpdateRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_plot_actor(conn, token, plot_id)
    existing = conn.execute("SELECT id FROM plots WHERE id = ?", (plot_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Plot not found")

    raw_ring = _extract_ring(body.geometry)
    ok, err, closed_ring = validate_polygon(raw_ring)
    if not ok:
        raise HTTPException(status_code=422, detail=err)

    _, acres = polygon_area_m2(closed_ring)
    c_lng, c_lat = centroid_lnglat(closed_ring)
    s_row = conn.execute("SELECT borewell_lat, borewell_lng FROM settings WHERE id = 1").fetchone()
    dist_m = round(
        haversine_m(float(s_row["borewell_lat"]), float(s_row["borewell_lng"]), c_lat, c_lng), 1
    )
    now_iso = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """
        UPDATE plots
        SET area_acre = ?, geometry = ?, centroid_lat = ?, centroid_lng = ?,
            distance_m = ?, distance_source = 'geometry', geometry_source = 'user', updated_at = ?
        WHERE id = ?
        """,
        (
            round(acres, 3),
            json.dumps({"type": "Polygon", "coordinates": [closed_ring]}),
            c_lat,
            c_lng,
            dist_m,
            now_iso,
            plot_id,
        ),
    )
    conn.commit()
    _emit_event(background_tasks, conn, "plot.geometry_updated", f"plot:{plot_id}", {"plot_id": plot_id})
    m = _build_map_payload(conn)
    return next(p for p in m["plots"] if p["id"] == plot_id)


@app.post("/api/plots")
def create_plot(
    body: PlotCreateRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
    if body.crop_key not in CROPS:
        raise HTTPException(status_code=422, detail=f"Unknown crop_key: {body.crop_key}")
    if body.soil_key not in SOILS:
        raise HTTPException(status_code=422, detail=f"Unknown soil_key: {body.soil_key}")
    if body.stage not in STAGES:
        raise HTTPException(status_code=422, detail=f"Unknown stage: {body.stage}")

    if body.geometry is not None:
        raw_ring = _extract_ring(body.geometry)
        ok, err, closed_ring = validate_polygon(raw_ring)
        if not ok:
            raise HTTPException(status_code=422, detail=err)
        _, acres = polygon_area_m2(closed_ring)
        c_lng, c_lat = centroid_lnglat(closed_ring)
        s_row = conn.execute("SELECT borewell_lat, borewell_lng FROM settings WHERE id = 1").fetchone()
        dist_m: float | None = round(
            haversine_m(float(s_row["borewell_lat"]), float(s_row["borewell_lng"]), c_lat, c_lng), 1
        )
        geom_json: str | None = json.dumps({"type": "Polygon", "coordinates": [closed_ring]})
        geom_source = "user"
        dist_source = "geometry"
    else:
        acres = float(body.area_acre)
        c_lng = None
        c_lat = None
        geom_json = None
        geom_source = "unmapped"
        if body.distance_m is not None:
            dist_m = round(float(body.distance_m), 1)
            dist_source = "manual"
        else:
            dist_m = _median_active_distance(conn)
            dist_source = "estimated"

    existing_ids = {r["id"] for r in conn.execute("SELECT id FROM plots").fetchall()}
    new_id = next(
        (ch for ch in "GHIJKLMNOPQRSTUVWXYZ" if ch not in existing_ids),
        f"P{len(existing_ids) + 1}",
    )
    farmer_id = f"F-{new_id}"
    dr_mm = 0.5 * compute_raw_mm(body.crop_key, body.soil_key)
    now_iso = datetime.now(timezone.utc).isoformat()
    farmer_name = body.farmer.strip()

    conn.execute(
        """
        INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at)
        VALUES (?, ?, ?, ?, 'farmer', 'active', ?, ?)
        """,
        (farmer_id, farmer_name, body.phone.strip(), hash_pin(body.pin), body.notes.strip(), now_iso),
    )
    conn.execute(
        """
        INSERT INTO plots (
            id, farmer, crop_key, area_acre, soil_key, stage,
            dr_mm, days_since_last_irrigation, input_source, reading_age_hours, updated_at,
            geometry, centroid_lat, centroid_lng, distance_m, conveyance_type, geometry_source,
            farmer_id, status, distance_source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
        """,
        (
            new_id,
            farmer_name,
            body.crop_key,
            round(acres, 3),
            body.soil_key,
            body.stage,
            dr_mm,
            3.0,
            "hand_feel",
            0.0,
            now_iso,
            geom_json,
            c_lat,
            c_lng,
            dist_m,
            body.conveyance_type,
            geom_source,
            farmer_id,
            dist_source,
        ),
    )
    conn.commit()
    _emit_event(
        background_tasks,
        conn,
        "farmer.created",
        f"plot:{new_id}",
        {"plot_id": new_id, "farmer_id": farmer_id, "farmer": farmer_name},
    )
    m = _build_map_payload(conn)
    return next(p for p in m["plots"] if p["id"] == new_id)


@app.post("/api/auth/login")
def auth_login(
    body: LoginRequest,
    response: Response,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM farmers WHERE id = ? AND status = 'active'",
        (body.farmer_id,),
    ).fetchone()
    if not row or not verify_pin(body.pin, row["pin_hash"]):
        raise HTTPException(status_code=401, detail="Invalid farmer ID or PIN")
    token = create_session(conn, row["id"], row["role"])
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
    )
    user = get_session_user(conn, token)
    return {"user": user, "token": token, "demo_mode": is_demo_mode()}


@app.post("/api/auth/demo-switch")
def auth_demo_switch(
    body: DemoSwitchRequest,
    response: Response,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    if not is_demo_mode():
        raise HTTPException(status_code=403, detail="Demo role switching is disabled")
    row = conn.execute(
        "SELECT * FROM farmers WHERE id = ? AND status = 'active'",
        (body.farmer_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Active farmer/coordinator not found")
    token = create_session(conn, row["id"], row["role"])
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
    )
    user = get_session_user(conn, token)
    return {"user": user, "token": token, "demo_mode": True}


@app.post("/api/auth/logout")
def auth_logout(
    response: Response,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, str]:
    delete_session(conn, token)
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return {"status": "logged_out"}


@app.get("/api/auth/me")
def auth_me(
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    user = get_session_user(conn, token)
    return {
        "authenticated": user is not None,
        "user": user,
        "demo_mode": is_demo_mode(),
    }


@app.get("/api/farmers")
def list_farmers(
    include_inactive: bool = Query(default=True),
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    user = get_session_user(conn, token)
    is_coord = user is None or user["role"] == "coordinator"
    where = "" if include_inactive else "WHERE f.status = 'active'"
    rows = conn.execute(
        f"""
        SELECT f.id, f.name, f.phone, f.role, f.status, f.notes, f.created_at, f.deactivated_at,
               p.id AS plot_id, p.crop_key, p.soil_key, p.stage, p.area_acre,
               p.distance_m, p.distance_source, p.conveyance_type, p.geometry_source
        FROM farmers f
        LEFT JOIN plots p ON p.farmer_id = f.id
        {where}
        ORDER BY CASE WHEN f.role = 'coordinator' THEN 0 ELSE 1 END, COALESCE(p.id, f.id)
        """
    ).fetchall()
    items: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        if not is_coord and (user is None or user["farmer_id"] != d["id"]):
            d["phone"] = ""
        items.append(d)
    return {"farmers": items}


@app.patch("/api/farmers/{farmer_id}")
def update_farmer(
    farmer_id: str,
    body: FarmerUpdateRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
    f_row = conn.execute("SELECT * FROM farmers WHERE id = ?", (farmer_id,)).fetchone()
    if not f_row:
        raise HTTPException(status_code=404, detail="Farmer not found")
    now_iso = datetime.now(timezone.utc).isoformat()

    f_updates: dict[str, Any] = {}
    if body.name is not None:
        f_updates["name"] = body.name.strip()
    if body.phone is not None:
        f_updates["phone"] = body.phone.strip()
    if body.notes is not None:
        f_updates["notes"] = body.notes.strip()
    if f_updates:
        clause = ", ".join(f"{k} = ?" for k in f_updates)
        conn.execute(f"UPDATE farmers SET {clause} WHERE id = ?", (*f_updates.values(), farmer_id))

    p_updates: dict[str, Any] = {}
    if body.name is not None:
        p_updates["farmer"] = body.name.strip()
    if body.crop_key is not None:
        if body.crop_key not in CROPS:
            raise HTTPException(status_code=422, detail=f"Unknown crop_key: {body.crop_key}")
        p_updates["crop_key"] = body.crop_key
    if body.soil_key is not None:
        if body.soil_key not in SOILS:
            raise HTTPException(status_code=422, detail=f"Unknown soil_key: {body.soil_key}")
        p_updates["soil_key"] = body.soil_key
    if body.stage is not None:
        if body.stage not in STAGES:
            raise HTTPException(status_code=422, detail=f"Unknown stage: {body.stage}")
        p_updates["stage"] = body.stage
    if body.area_acre is not None:
        p_updates["area_acre"] = round(float(body.area_acre), 3)
    if body.conveyance_type is not None:
        p_updates["conveyance_type"] = body.conveyance_type
    if body.distance_m is not None:
        p_updates["distance_m"] = round(float(body.distance_m), 1)
        p_updates["distance_source"] = "manual"
    if p_updates:
        p_updates["updated_at"] = now_iso
        clause = ", ".join(f"{k} = ?" for k in p_updates)
        conn.execute(f"UPDATE plots SET {clause} WHERE farmer_id = ?", (*p_updates.values(), farmer_id))

    conn.commit()
    _emit_event(background_tasks, conn, "farmer.updated", f"farmer:{farmer_id}", {"farmer_id": farmer_id})
    return {"status": "updated", "farmer_id": farmer_id}


@app.patch("/api/farmers/{farmer_id}/status")
def set_farmer_status(
    farmer_id: str,
    body: FarmerStatusRequest,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
    token: str | None = Depends(extract_token),
) -> dict[str, Any]:
    require_coordinator(conn, token)
    f_row = conn.execute("SELECT * FROM farmers WHERE id = ?", (farmer_id,)).fetchone()
    if not f_row:
        raise HTTPException(status_code=404, detail="Farmer not found")
    if f_row["role"] == "coordinator":
        raise HTTPException(status_code=422, detail="Cannot deactivate coordinator")

    deact_at = datetime.now(timezone.utc).isoformat() if body.status == "inactive" else None
    conn.execute(
        "UPDATE farmers SET status = ?, deactivated_at = ? WHERE id = ?",
        (body.status, deact_at, farmer_id),
    )
    conn.execute(
        "UPDATE plots SET status = ?, deactivated_at = ? WHERE farmer_id = ?",
        (body.status, deact_at, farmer_id),
    )
    conn.commit()
    _emit_event(
        background_tasks,
        conn,
        "farmer.deactivated" if body.status == "inactive" else "farmer.updated",
        f"farmer:{farmer_id}",
        {"farmer_id": farmer_id, "status": body.status},
    )
    return {"status": body.status, "farmer_id": farmer_id}


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    group_id: str | None = None,
    token: str | None = None,
) -> None:
    conn = get_connection()
    authorised_groups: set[str] | None = None
    try:
        if group_id is not None or token is not None:
            user = get_session_user(conn, token)
            if not user:
                await websocket.close(code=4401)
                return
            rows = conn.execute(
                "SELECT group_id FROM borewell_memberships WHERE farmer_id = ? AND status = 'active'",
                (user["farmer_id"],),
            ).fetchall()
            authorised_groups = {r["group_id"] for r in rows}
            if group_id and group_id not in authorised_groups:
                await websocket.close(code=4403)
                return

        await ws_manager.connect(websocket, group_ids=authorised_groups)
        version = get_event_version(conn)
        latest = conn.execute("SELECT id FROM plans ORDER BY id DESC LIMIT 1").fetchone()
        await websocket.send_json(
            build_event(
                "hello",
                group_id or "system",
                version,
                {"active_plan_id": latest["id"] if latest else None, "group_scoped": authorised_groups is not None},
            )
        )
    finally:
        conn.close()

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)
