"""Community Borewell Sharing Network API router for NeerNeeti / Vasudha Mithra."""

from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
import sqlite3
import time
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from .auth import create_session, extract_token, get_session_user, hash_pin
from .db import get_connection
from .engine.allocator import allocate_water
from .engine.conveyance import compute_conveyance_factor
from .engine.crops import CROPS, SOILS, STAGES, compute_raw_mm, compute_taw_mm
from .engine.explain import explain_turn
from .engine.geo import centroid_lnglat, haversine_m, validate_polygon
from .engine.ledger import (
    DeliveryRecord,
    compute_debts_and_nudges,
    compute_fairness_gap,
    compute_priority,
    compute_received_ratios,
)
from .engine.needscore import compute_needscore
from .engine.passbook import GENESIS_HASH, compute_delivery_hash
from .engine.quorum import compute_quorum
from .engine.replan import replan_from_event
from .engine.scheduler import compute_supply_cap_L, schedule_turns
from .engine.soil_input import soil_input_to_depletion
from .engine.waterbalance import plot_demand_litres
from .weather import get_weather
from .ws import build_event, next_event_version, ws_manager

router = APIRouter(tags=["borewell-groups"])

# Simple sliding-window rate limiter for invitation preview & join endpoints
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
RATE_LIMIT_MAX = 60
RATE_LIMIT_WINDOW_S = 60.0


def _check_rate_limit(key: str) -> None:
    now = time.monotonic()
    q = _RATE_BUCKETS[key]
    while q and now - q[0] > RATE_LIMIT_WINDOW_S:
        q.popleft()
    if len(q) >= RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment before trying again.",
        )
    q.append(now)


def _hash_invite_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_auth_user(token: str | None = Depends(extract_token)) -> dict[str, Any]:
    conn = get_connection()
    try:
        user = get_session_user(conn, token)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Sign in to continue.",
            )
        return user
    finally:
        conn.close()


def _require_member(
    conn: sqlite3.Connection, group_id: str, farmer_id: str
) -> sqlite3.Row:
    row = conn.execute(
        """
        SELECT * FROM borewell_memberships
        WHERE group_id = ? AND farmer_id = ? AND status = 'active'
        """,
        (group_id, farmer_id),
    ).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this borewell group.",
        )
    return row


def _require_coordinator(
    conn: sqlite3.Connection, group_id: str, farmer_id: str
) -> sqlite3.Row:
    member = _require_member(conn, group_id, farmer_id)
    if member["role"] != "coordinator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Coordinator permission required for this action.",
        )
    return member


def _record_group_event(
    conn: sqlite3.Connection,
    group_id: str,
    actor_farmer_id: str,
    event_type: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], int]:
    now = _now_iso()
    evt_id = f"gev_{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO group_events (id, group_id, actor_farmer_id, event_type, summary, payload_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (evt_id, group_id, actor_farmer_id, event_type, summary, json.dumps(payload or {}), now),
    )
    ver = next_event_version(conn)
    conn.commit()
    ws_evt = build_event(
        event_type,
        group_id,
        ver,
        {"group_id": group_id, "summary": summary, **(payload or {})},
    )
    return ws_evt, ver


def _schedule_group_broadcast(
    background_tasks: BackgroundTasks, group_id: str, ws_evt: dict[str, Any]
) -> None:
    background_tasks.add_task(ws_manager.broadcast_group, group_id, ws_evt)


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------


class AuthBridgeRequest(BaseModel):
    farmer_id: str | None = None
    name: str = Field(..., min_length=1, max_length=120)
    email: str | None = None
    phone: str = ""


class MyParcelCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    area_acre: float = Field(..., gt=0.05, le=100.0)
    crop_key: str = "ragi"
    soil_key: str = "red_loam"
    stage: str = "development"
    geometry: dict[str, Any] | None = None


class GroupCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = ""
    location_label: str = ""
    source_name: str = Field(default="Shared Borewell 01", min_length=1, max_length=120)
    source_lat: float | None = None
    source_lng: float | None = None
    capacity_lpm: float = Field(default=300.0, gt=0.0, le=5000.0)
    stock_L: float = Field(default=108000.0, ge=0.0, le=5000000.0)
    is_capacity_known: bool = True
    windows: list[list[int]] = Field(default_factory=lambda: [[360, 600], [1080, 1200]])
    parcel_id: str | None = None
    tail_end_shield: bool = False
    lifeline_pct: float = Field(default=0.0, ge=0.0, le=0.5)
    max_members: int = Field(default=30, ge=2, le=200)


class GroupRulesUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    tail_end_shield: bool | None = None
    lifeline_pct: float | None = Field(default=None, ge=0.0, le=0.5)
    max_members: int | None = Field(default=None, ge=2, le=200)


class InvitationCreateRequest(BaseModel):
    expires_hours: int = Field(default=72, ge=1, le=720)
    max_uses: int = Field(default=25, ge=1, le=200)


class JoinViaInviteRequest(BaseModel):
    parcel_id: str = Field(..., min_length=1)


class RejectRequestBody(BaseModel):
    reason: str = ""


class GroupReplanRequest(BaseModel):
    type: str = Field(..., pattern="^(shortage|power_cut|normal)$")
    params: dict[str, Any] = Field(default_factory=dict)
    at_time_min: int = 485


class GroupSabhaVoteRequest(BaseModel):
    vote: str = Field(..., pattern="^(agree|concern)$")
    concern: str = ""


class GroupSoilObservationRequest(BaseModel):
    parcel_id: str = Field(..., min_length=1)
    choice: str = Field(..., pattern="^(crumbles|loose_ball|sticky)$")


# ---------------------------------------------------------------------------
# 1. Auth Bridge (Vasudha Mithra / Multi-Farmer Sessions)
# ---------------------------------------------------------------------------


@router.post("/api/groups/auth/bridge")
def auth_bridge(req: AuthBridgeRequest):
    """Ensure a logged-in Vasudha Mithra user has a persistent farmer_id & nn_session token."""
    conn = get_connection()
    try:
        clean_name = req.name.strip()
        base_key = (req.farmer_id or req.email or req.phone or clean_name).strip().lower()
        digest = hashlib.sha256(base_key.encode("utf-8")).hexdigest()[:12]
        farmer_id = req.farmer_id.strip() if req.farmer_id else f"frm_{digest}"

        existing = conn.execute("SELECT id, name, status FROM farmers WHERE id = ?", (farmer_id,)).fetchone()
        now = _now_iso()
        if not existing:
            conn.execute(
                """
                INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at)
                VALUES (?, ?, ?, ?, 'farmer', 'active', ?, ?)
                """,
                (farmer_id, clean_name, req.phone.strip(), hash_pin(secrets.token_hex(8)), req.email or "", now),
            )
            conn.commit()
        elif existing["status"] != "active":
            raise HTTPException(status_code=403, detail="Farmer account is inactive.")

        token = create_session(conn, farmer_id, "farmer")
        return {
            "token": token,
            "farmer": {
                "farmer_id": farmer_id,
                "name": existing["name"] if existing else clean_name,
                "role": "farmer",
            },
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 2. Farmer's Own Parcels
# ---------------------------------------------------------------------------


@router.get("/api/groups/my-parcels")
def get_my_parcels(user: dict[str, Any] = Depends(_require_auth_user)):
    """Return parcels owned/registered by the authenticated farmer."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, farmer, crop_key, area_acre, soil_key, stage, dr_mm,
                   geometry, centroid_lat, centroid_lng, distance_m, status, updated_at
            FROM plots
            WHERE farmer_id = ? AND status = 'active'
            ORDER BY updated_at DESC
            """,
            (user["farmer_id"],),
        ).fetchall()
        parcels = []
        for r in rows:
            parcels.append(
                {
                    "id": r["id"],
                    "name": r["farmer"],
                    "crop_key": r["crop_key"],
                    "crop_en": CROPS.get(r["crop_key"], CROPS["ragi"]).name_en,
                    "area_acre": r["area_acre"],
                    "soil_key": r["soil_key"],
                    "stage": r["stage"],
                    "geometry_status": "mapped" if r["geometry"] else "unmapped",
                    "has_geometry": bool(r["geometry"]),
                    "updated_at": r["updated_at"],
                }
            )
        return {"parcels": parcels}
    finally:
        conn.close()


@router.post("/api/groups/my-parcels", status_code=201)
def create_my_parcel(
    req: MyParcelCreateRequest, user: dict[str, Any] = Depends(_require_auth_user)
):
    """Register a land parcel for the authenticated farmer (geometry optional)."""
    if req.crop_key not in CROPS:
        raise HTTPException(status_code=400, detail="Unsupported crop_key")
    if req.soil_key not in SOILS:
        raise HTTPException(status_code=400, detail="Unsupported soil_key")
    if req.stage not in STAGES:
        raise HTTPException(status_code=400, detail="Unsupported stage")

    geom_json = None
    c_lat = None
    c_lng = None
    geom_source = "unmapped"
    if req.geometry is not None:
        raw_ring = (req.geometry.get("coordinates") or [[]])[0]
        ok, err, closed_ring = validate_polygon(raw_ring)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Invalid GeoJSON polygon: {err}")
        clean_geom = {"type": "Polygon", "coordinates": [closed_ring]}
        geom_json = json.dumps(clean_geom)
        c_lng, c_lat = centroid_lnglat(closed_ring)
        geom_source = "user"

    raw_mm = compute_raw_mm(req.crop_key, req.soil_key)
    dr_mm = round(raw_mm * 0.5, 2)
    parcel_id = f"P_{uuid.uuid4().hex[:8].upper()}"
    now = _now_iso()

    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO plots (
                id, farmer, crop_key, area_acre, soil_key, stage, dr_mm,
                days_since_last_irrigation, input_source, reading_age_hours,
                updated_at, geometry, centroid_lat, centroid_lng, distance_m,
                conveyance_type, geometry_source, farmer_id, status, distance_source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 2, 'default', 48, ?, ?, ?, ?, NULL, 'channel', ?, ?, 'active', ?)
            """,
            (
                parcel_id,
                req.name.strip(),
                req.crop_key,
                req.area_acre,
                req.soil_key,
                req.stage,
                dr_mm,
                now,
                geom_json,
                c_lat,
                c_lng,
                geom_source,
                user["farmer_id"],
                "geometry" if geom_json else "unmapped",
            ),
        )
        conn.commit()
        return {
            "id": parcel_id,
            "name": req.name.strip(),
            "area_acre": req.area_acre,
            "crop_key": req.crop_key,
            "soil_key": req.soil_key,
            "stage": req.stage,
            "has_geometry": bool(geom_json),
            "geometry_status": "mapped" if geom_json else "unmapped",
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 3. Borewell Groups CRUD & Rules
# ---------------------------------------------------------------------------


@router.get("/api/groups")
def list_my_groups(user: dict[str, Any] = Depends(_require_auth_user)):
    """List borewell groups where the authenticated user is an active member."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT g.*, m.role AS my_role, s.name AS source_name, s.capacity_lpm, s.stock_L, s.is_capacity_known,
                   f.name AS coordinator_name,
                   (SELECT COUNT(*) FROM borewell_memberships bm WHERE bm.group_id = g.id AND bm.status = 'active') AS member_count,
                   (SELECT COUNT(*) FROM join_requests jr WHERE jr.group_id = g.id AND jr.status = 'pending') AS pending_requests_count
            FROM borewell_groups g
            JOIN borewell_memberships m ON m.group_id = g.id AND m.farmer_id = ? AND m.status = 'active'
            JOIN borewell_sources s ON s.id = g.source_id
            JOIN farmers f ON f.id = g.coordinator_farmer_id
            ORDER BY g.created_at DESC
            """,
            (user["farmer_id"],),
        ).fetchall()
        groups = []
        for r in rows:
            groups.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "description": r["description"],
                    "location_label": r["location_label"],
                    "status": r["status"],
                    "my_role": r["my_role"],
                    "coordinator_name": r["coordinator_name"],
                    "source_name": r["source_name"],
                    "capacity_lpm": r["capacity_lpm"],
                    "stock_L": r["stock_L"],
                    "is_capacity_known": bool(r["is_capacity_known"]),
                    "member_count": r["member_count"],
                    "pending_requests_count": r["pending_requests_count"] if r["my_role"] == "coordinator" else 0,
                    "created_at": r["created_at"],
                }
            )
        return {"groups": groups}
    finally:
        conn.close()


@router.post("/api/groups", status_code=201)
def create_borewell_group(
    req: GroupCreateRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Create a borewell-sharing group; creator becomes initial coordinator."""
    conn = get_connection()
    try:
        if req.parcel_id:
            owned = conn.execute(
                "SELECT id FROM plots WHERE id = ? AND farmer_id = ? AND status = 'active'",
                (req.parcel_id, user["farmer_id"]),
            ).fetchone()
            if not owned:
                raise HTTPException(
                    status_code=403,
                    detail="Selected parcel does not belong to your account.",
                )

        now = _now_iso()
        source_id = f"src_{uuid.uuid4().hex[:10]}"
        group_id = f"grp_{uuid.uuid4().hex[:10]}"
        mem_id = f"mem_{uuid.uuid4().hex[:10]}"
        rules = {
            "tail_end_shield": req.tail_end_shield,
            "lifeline_pct": req.lifeline_pct,
        }

        conn.execute(
            """
            INSERT INTO borewell_sources (id, name, lat, lng, capacity_lpm, stock_L, windows_json, is_capacity_known, created_by_farmer_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source_id,
                req.source_name.strip(),
                req.source_lat,
                req.source_lng,
                req.capacity_lpm,
                req.stock_L,
                json.dumps(req.windows),
                1 if req.is_capacity_known else 0,
                user["farmer_id"],
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO borewell_groups (id, name, description, location_label, source_id, coordinator_farmer_id, status, rules_json, max_members, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'accepting', ?, ?, ?)
            """,
            (
                group_id,
                req.name.strip(),
                req.description.strip(),
                req.location_label.strip(),
                source_id,
                user["farmer_id"],
                json.dumps(rules),
                req.max_members,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO borewell_memberships (id, group_id, farmer_id, role, status, joined_at)
            VALUES (?, ?, ?, 'coordinator', 'active', ?)
            """,
            (mem_id, group_id, user["farmer_id"], now),
        )
        if req.parcel_id:
            conn.execute(
                """
                INSERT INTO group_parcel_associations (id, group_id, farmer_id, parcel_id, status, associated_at)
                VALUES (?, ?, ?, ?, 'active', ?)
                """,
                (f"gpa_{uuid.uuid4().hex[:10]}", group_id, user["farmer_id"], req.parcel_id, now),
            )

        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "group_created",
            f"{user['name']} created borewell group '{req.name.strip()}'",
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


def _build_group_detail(conn: sqlite3.Connection, group_id: str, viewer_farmer_id: str) -> dict[str, Any]:
    g = conn.execute(
        """
        SELECT g.*, f.name AS coordinator_name,
               s.name AS source_name, s.lat AS source_lat, s.lng AS source_lng,
               s.capacity_lpm, s.stock_L, s.windows_json, s.is_capacity_known
        FROM borewell_groups g
        JOIN farmers f ON f.id = g.coordinator_farmer_id
        JOIN borewell_sources s ON s.id = g.source_id
        WHERE g.id = ?
        """,
        (group_id,),
    ).fetchone()
    if not g:
        raise HTTPException(status_code=404, detail="Borewell group not found.")

    my_mem = _require_member(conn, group_id, viewer_farmer_id)
    is_coord = my_mem["role"] == "coordinator"

    members_rows = conn.execute(
        """
        SELECT m.farmer_id, m.role, m.status, m.joined_at, f.name,
               gpa.parcel_id, p.farmer AS parcel_name, p.area_acre, p.crop_key, p.soil_key, p.stage,
               p.geometry, p.centroid_lat, p.centroid_lng, p.dr_mm
        FROM borewell_memberships m
        JOIN farmers f ON f.id = m.farmer_id
        LEFT JOIN group_parcel_associations gpa ON gpa.group_id = m.group_id AND gpa.farmer_id = m.farmer_id AND gpa.status = 'active'
        LEFT JOIN plots p ON p.id = gpa.parcel_id
        WHERE m.group_id = ? AND m.status = 'active'
        ORDER BY m.joined_at ASC
        """,
        (group_id,),
    ).fetchall()

    members = []
    for r in members_rows:
        dist_m = None
        if r["centroid_lat"] is not None and r["centroid_lng"] is not None and g["source_lat"] is not None and g["source_lng"] is not None:
            dist_m = round(haversine_m(g["source_lat"], g["source_lng"], r["centroid_lat"], r["centroid_lng"]), 1)
        members.append(
            {
                "farmer_id": r["farmer_id"],
                "name": r["name"],
                "role": r["role"],
                "joined_at": r["joined_at"],
                "parcel_id": r["parcel_id"],
                "parcel_name": r["parcel_name"],
                "area_acre": r["area_acre"],
                "crop_key": r["crop_key"],
                "crop_en": CROPS[r["crop_key"]].name_en if r["crop_key"] in CROPS else None,
                "soil_key": r["soil_key"],
                "stage": r["stage"],
                "dr_mm": r["dr_mm"],
                "has_geometry": bool(r["geometry"]),
                "geometry": json.loads(r["geometry"]) if r["geometry"] else None,
                "centroid": {"lat": r["centroid_lat"], "lng": r["centroid_lng"]} if r["centroid_lat"] is not None else None,
                "distance_m": dist_m,
            }
        )

    pending_requests = []
    invitations = []
    if is_coord:
        req_rows = conn.execute(
            """
            SELECT jr.*, f.name AS farmer_name, p.farmer AS parcel_name, p.area_acre, p.crop_key, p.geometry
            FROM join_requests jr
            JOIN farmers f ON f.id = jr.farmer_id
            JOIN plots p ON p.id = jr.parcel_id
            WHERE jr.group_id = ? AND jr.status = 'pending'
            ORDER BY jr.created_at ASC
            """,
            (group_id,),
        ).fetchall()
        for rr in req_rows:
            pending_requests.append(
                {
                    "id": rr["id"],
                    "farmer_id": rr["farmer_id"],
                    "farmer_name": rr["farmer_name"],
                    "parcel_id": rr["parcel_id"],
                    "parcel_name": rr["parcel_name"],
                    "area_acre": rr["area_acre"],
                    "crop_en": CROPS[rr["crop_key"]].name_en if rr["crop_key"] in CROPS else rr["crop_key"],
                    "has_geometry": bool(rr["geometry"]),
                    "created_at": rr["created_at"],
                }
            )

        inv_rows = conn.execute(
            """
            SELECT id, expires_at, max_uses, uses_count, revoked_at, created_at
            FROM group_invitations
            WHERE group_id = ?
            ORDER BY created_at DESC
            LIMIT 20
            """,
            (group_id,),
        ).fetchall()
        for ir in inv_rows:
            invitations.append(dict(ir))

    session_row = conn.execute(
        "SELECT * FROM sharing_sessions WHERE group_id = ? ORDER BY started_at DESC LIMIT 1",
        (group_id,),
    ).fetchone()

    run_row = conn.execute(
        "SELECT * FROM allocation_runs WHERE group_id = ? ORDER BY created_at DESC LIMIT 1",
        (group_id,),
    ).fetchone()
    latest_run = None
    if run_row:
        latest_run = {
            "id": run_row["id"],
            "session_id": run_row["session_id"],
            "created_at": run_row["created_at"],
            "plan": json.loads(run_row["plan_json"]),
        }

    sabha_row = conn.execute(
        "SELECT * FROM sabha_sessions WHERE group_id = ? ORDER BY opened_at DESC LIMIT 1",
        (group_id,),
    ).fetchone()
    sabha = None
    if sabha_row:
        vote_rows = conn.execute(
            """
            SELECT sv.*, f.name AS farmer_name
            FROM sabha_votes sv
            JOIN farmers f ON f.id = sv.farmer_id
            WHERE sv.sabha_session_id = ?
            ORDER BY sv.created_at ASC
            """,
            (sabha_row["id"],),
        ).fetchall()
        agree_count = sum(1 for v in vote_rows if v["vote"] == "agree")
        sabha = {
            "id": sabha_row["id"],
            "allocation_run_id": sabha_row["allocation_run_id"],
            "status": sabha_row["status"],
            "eligible_farmer_ids": json.loads(sabha_row["eligible_farmer_ids_json"]),
            "quorum_required": sabha_row["quorum_required"],
            "agree_count": agree_count,
            "quorum_reached": agree_count >= sabha_row["quorum_required"],
            "opened_at": sabha_row["opened_at"],
            "confirmed_at": sabha_row["confirmed_at"],
            "votes": [dict(v) for v in vote_rows],
        }

    receipts_rows = conn.execute(
        """
        SELECT ar.*, f.name AS farmer_name
        FROM allocation_receipts ar
        JOIN farmers f ON f.id = ar.farmer_id
        WHERE ar.group_id = ?
        ORDER BY ar.created_at DESC
        LIMIT 50
        """,
        (group_id,),
    ).fetchall()

    events_rows = conn.execute(
        "SELECT * FROM group_events WHERE group_id = ? ORDER BY created_at DESC LIMIT 30",
        (group_id,),
    ).fetchall()

    return {
        "group": {
            "id": g["id"],
            "name": g["name"],
            "description": g["description"],
            "location_label": g["location_label"],
            "status": g["status"],
            "coordinator_farmer_id": g["coordinator_farmer_id"],
            "coordinator_name": g["coordinator_name"],
            "rules": json.loads(g["rules_json"] or "{}"),
            "max_members": g["max_members"],
            "created_at": g["created_at"],
        },
        "my_role": my_mem["role"],
        "my_farmer_id": viewer_farmer_id,
        "source": {
            "id": g["source_id"],
            "name": g["source_name"],
            "lat": g["source_lat"],
            "lng": g["source_lng"],
            "capacity_lpm": g["capacity_lpm"],
            "stock_L": g["stock_L"],
            "windows": json.loads(g["windows_json"]),
            "is_capacity_known": bool(g["is_capacity_known"]),
        },
        "members": members,
        "pending_requests": pending_requests,
        "invitations": invitations,
        "current_session": dict(session_row) if session_row else None,
        "latest_allocation": latest_run,
        "sabha": sabha,
        "receipts": [dict(r) for r in receipts_rows],
        "events": [dict(e) for e in events_rows],
    }


@router.get("/api/groups/{group_id}")
def get_group_detail(group_id: str, user: dict[str, Any] = Depends(_require_auth_user)):
    conn = get_connection()
    try:
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.patch("/api/groups/{group_id}/rules")
def update_group_rules(
    group_id: str,
    req: GroupRulesUpdateRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        g = conn.execute("SELECT * FROM borewell_groups WHERE id = ?", (group_id,)).fetchone()
        if not g:
            raise HTTPException(status_code=404, detail="Group not found")
        rules = json.loads(g["rules_json"] or "{}")
        if req.tail_end_shield is not None:
            rules["tail_end_shield"] = req.tail_end_shield
        if req.lifeline_pct is not None:
            rules["lifeline_pct"] = req.lifeline_pct

        conn.execute(
            """
            UPDATE borewell_groups
            SET name = COALESCE(?, name),
                description = COALESCE(?, description),
                max_members = COALESCE(?, max_members),
                rules_json = ?
            WHERE id = ?
            """,
            (req.name, req.description, req.max_members, json.dumps(rules), group_id),
        )
        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "group_settings_changed", "Group sharing rules updated"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 4. Secure Invitations & Joining Flow
# ---------------------------------------------------------------------------


@router.post("/api/groups/{group_id}/invitations", status_code=201)
def create_invitation(
    group_id: str,
    req: InvitationCreateRequest,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Generate a cryptographically random invitation token; store only its SHA-256 hash."""
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        raw_token = secrets.token_urlsafe(24)
        inv_id = f"inv_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        expires_at = (now + timedelta(hours=req.expires_hours)).isoformat()

        conn.execute(
            """
            INSERT INTO group_invitations (id, group_id, token_hash, created_by_farmer_id, expires_at, max_uses, uses_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (inv_id, group_id, _hash_invite_token(raw_token), user["farmer_id"], expires_at, req.max_uses, now.isoformat()),
        )
        conn.commit()
        return {
            "id": inv_id,
            "invite_token": raw_token,
            "expires_at": expires_at,
            "max_uses": req.max_uses,
        }
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/invitations/{inv_id}/revoke")
def revoke_invitation(
    group_id: str,
    inv_id: str,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        now = _now_iso()
        cur = conn.execute(
            "UPDATE group_invitations SET revoked_at = ? WHERE id = ? AND group_id = ? AND revoked_at IS NULL",
            (now, inv_id, group_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Active invitation not found.")
        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "invitation_revoked", "An invitation link was revoked"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return {"revoked": True, "id": inv_id}
    finally:
        conn.close()


def _resolve_invitation(conn: sqlite3.Connection, raw_token: str) -> tuple[sqlite3.Row, str]:
    inv = conn.execute(
        """
        SELECT i.*, g.name AS group_name, g.description AS group_description,
               g.location_label, g.rules_json, g.max_members, g.status AS group_status,
               f.name AS coordinator_name,
               (SELECT COUNT(*) FROM borewell_memberships bm WHERE bm.group_id = g.id AND bm.status = 'active') AS member_count
        FROM group_invitations i
        JOIN borewell_groups g ON g.id = i.group_id
        JOIN farmers f ON f.id = g.coordinator_farmer_id
        WHERE i.token_hash = ?
        """,
        (_hash_invite_token(raw_token),),
    ).fetchone()
    if not inv:
        return None, "invalid"
    if inv["revoked_at"] is not None:
        return inv, "revoked"
    if datetime.fromisoformat(inv["expires_at"]) < datetime.now(timezone.utc):
        return inv, "expired"
    if inv["uses_count"] >= inv["max_uses"] or inv["member_count"] >= inv["max_members"]:
        return inv, "full"
    return inv, "valid"


@router.get("/api/invitations/{raw_token}")
def preview_invitation(
    raw_token: str,
    request: Request,
    token: str | None = Depends(extract_token),
):
    """Public invitation preview: exposes only safe summary metadata, never private farmer records."""
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(f"preview:{client_ip}")

    conn = get_connection()
    try:
        inv, inv_status = _resolve_invitation(conn, raw_token)
        if not inv:
            return {"status": "invalid", "message": "This invitation link is invalid."}

        user = get_session_user(conn, token)
        membership_state = "unauthenticated"
        if user:
            active_mem = conn.execute(
                "SELECT 1 FROM borewell_memberships WHERE group_id = ? AND farmer_id = ? AND status = 'active'",
                (inv["group_id"], user["farmer_id"]),
            ).fetchone()
            if active_mem:
                membership_state = "already_member"
            else:
                pending_req = conn.execute(
                    "SELECT 1 FROM join_requests WHERE group_id = ? AND farmer_id = ? AND status = 'pending'",
                    (inv["group_id"], user["farmer_id"]),
                ).fetchone()
                membership_state = "already_pending" if pending_req else "eligible"

        return {
            "status": inv_status,
            "membership_state": membership_state,
            "group_name": inv["group_name"],
            "description": inv["group_description"],
            "coordinator_name": inv["coordinator_name"],
            "member_count": inv["member_count"],
            "location_label": inv["location_label"],
            "expires_at": inv["expires_at"],
            "rules": json.loads(inv["rules_json"] or "{}"),
        }
    finally:
        conn.close()


@router.post("/api/invitations/{raw_token}/join", status_code=201)
def request_to_join(
    raw_token: str,
    req: JoinViaInviteRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Submit a join request for an invitation link using one of the farmer's own parcels."""
    _check_rate_limit(f"join:{user['farmer_id']}")

    conn = get_connection()
    try:
        inv, inv_status = _resolve_invitation(conn, raw_token)
        if inv_status == "invalid":
            raise HTTPException(status_code=404, detail="Invalid invitation link.")
        if inv_status == "revoked":
            raise HTTPException(status_code=410, detail="This invitation link has been revoked.")
        if inv_status == "expired":
            raise HTTPException(status_code=410, detail="This invitation link has expired.")
        if inv_status == "full":
            raise HTTPException(status_code=409, detail="This borewell group is currently full.")

        group_id = inv["group_id"]
        if conn.execute(
            "SELECT 1 FROM borewell_memberships WHERE group_id = ? AND farmer_id = ? AND status = 'active'",
            (group_id, user["farmer_id"]),
        ).fetchone():
            raise HTTPException(status_code=409, detail="You are already a member of this borewell group.")

        if conn.execute(
            "SELECT 1 FROM join_requests WHERE group_id = ? AND farmer_id = ? AND status = 'pending'",
            (group_id, user["farmer_id"]),
        ).fetchone():
            raise HTTPException(status_code=409, detail="You already have a pending join request for this group.")

        owned = conn.execute(
            "SELECT id, farmer FROM plots WHERE id = ? AND farmer_id = ? AND status = 'active'",
            (req.parcel_id, user["farmer_id"]),
        ).fetchone()
        if not owned:
            raise HTTPException(status_code=403, detail="You can only associate your own registered land parcel.")

        req_id = f"jreq_{uuid.uuid4().hex[:10]}"
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO join_requests (id, group_id, farmer_id, parcel_id, invitation_id, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?)
            """,
            (req_id, group_id, user["farmer_id"], req.parcel_id, inv["id"], now),
        )
        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "join_request_created",
            f"{user['name']} requested to join with parcel {owned['farmer']}",
            {"request_id": req_id, "farmer_id": user["farmer_id"]},
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return {
            "request_id": req_id,
            "status": "pending",
            "message": "Your request has been sent to the borewell group coordinator.",
        }
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/requests/{req_id}/approve")
def approve_join_request(
    group_id: str,
    req_id: str,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        jr = conn.execute(
            "SELECT * FROM join_requests WHERE id = ? AND group_id = ?",
            (req_id, group_id),
        ).fetchone()
        if not jr:
            raise HTTPException(status_code=404, detail="Join request not found.")
        if jr["status"] != "pending":
            raise HTTPException(status_code=409, detail="Join request has already been processed.")

        now = _now_iso()
        # Grant ordinary member role ONLY (never coordinator via invite)
        existing_mem = conn.execute(
            "SELECT id FROM borewell_memberships WHERE group_id = ? AND farmer_id = ?",
            (group_id, jr["farmer_id"]),
        ).fetchone()
        if existing_mem:
            conn.execute(
                "UPDATE borewell_memberships SET role = 'member', status = 'active', joined_at = ?, left_at = NULL WHERE id = ?",
                (now, existing_mem["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO borewell_memberships (id, group_id, farmer_id, role, status, joined_at)
                VALUES (?, ?, ?, 'member', 'active', ?)
                """,
                (f"mem_{uuid.uuid4().hex[:10]}", group_id, jr["farmer_id"], now),
            )

        conn.execute(
            """
            INSERT INTO group_parcel_associations (id, group_id, farmer_id, parcel_id, status, associated_at)
            VALUES (?, ?, ?, ?, 'active', ?)
            ON CONFLICT(group_id, parcel_id) DO UPDATE SET status = 'active', associated_at = excluded.associated_at
            """,
            (f"gpa_{uuid.uuid4().hex[:10]}", group_id, jr["farmer_id"], jr["parcel_id"], now),
        )
        conn.execute(
            "UPDATE join_requests SET status = 'approved', reviewed_by_farmer_id = ?, reviewed_at = ? WHERE id = ?",
            (user["farmer_id"], now, req_id),
        )
        if jr["invitation_id"]:
            conn.execute(
                "UPDATE group_invitations SET uses_count = uses_count + 1 WHERE id = ?",
                (jr["invitation_id"],),
            )

        farmer_row = conn.execute("SELECT name FROM farmers WHERE id = ?", (jr["farmer_id"],)).fetchone()
        farmer_name = farmer_row["name"] if farmer_row else jr["farmer_id"]
        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "member_joined",
            f"{farmer_name} joined the borewell group",
            {"farmer_id": jr["farmer_id"], "request_id": req_id},
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/requests/{req_id}/reject")
def reject_join_request(
    group_id: str,
    req_id: str,
    req: RejectRequestBody,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        now = _now_iso()
        cur = conn.execute(
            """
            UPDATE join_requests
            SET status = 'rejected', reason = ?, reviewed_by_farmer_id = ?, reviewed_at = ?
            WHERE id = ? AND group_id = ? AND status = 'pending'
            """,
            (req.reason.strip(), user["farmer_id"], now, req_id, group_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Pending join request not found.")
        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "join_request_rejected",
            "A join request was declined",
            {"request_id": req_id},
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/members/{farmer_id}/remove")
def remove_member(
    group_id: str,
    farmer_id: str,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        if farmer_id == user["farmer_id"]:
            raise HTTPException(status_code=400, detail="Coordinator cannot remove themselves directly.")
        now = _now_iso()
        cur = conn.execute(
            "UPDATE borewell_memberships SET status = 'removed', left_at = ? WHERE group_id = ? AND farmer_id = ? AND status = 'active'",
            (now, group_id, farmer_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Active member not found.")
        conn.execute(
            "UPDATE group_parcel_associations SET status = 'inactive' WHERE group_id = ? AND farmer_id = ?",
            (group_id, farmer_id),
        )
        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "member_deactivated", f"Member {farmer_id} removed from group"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/leave")
def leave_group(
    group_id: str,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        mem = _require_member(conn, group_id, user["farmer_id"])
        if mem["role"] == "coordinator":
            raise HTTPException(
                status_code=400,
                detail="Coordinator cannot leave while leading the group.",
            )
        now = _now_iso()
        conn.execute(
            "UPDATE borewell_memberships SET status = 'left', left_at = ? WHERE id = ?",
            (now, mem["id"]),
        )
        conn.execute(
            "UPDATE group_parcel_associations SET status = 'inactive' WHERE group_id = ? AND farmer_id = ?",
            (group_id, user["farmer_id"]),
        )
        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "member_left", f"{user['name']} left the borewell group"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return {"left": True, "group_id": group_id}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 5. Sharing Session & NeerNeeti Allocation Engine
# ---------------------------------------------------------------------------


def _run_group_allocation(
    conn: sqlite3.Connection,
    group_id: str,
    session_id: str,
    actor_farmer_id: str,
    scenario: str = "normal",
    shortage_pct: float = 0.0,
    cut_window: tuple[int, int] | None = None,
) -> dict[str, Any]:
    g = conn.execute(
        """
        SELECT g.*, s.lat AS source_lat, s.lng AS source_lng,
               s.capacity_lpm, s.stock_L, s.windows_json, s.is_capacity_known
        FROM borewell_groups g
        JOIN borewell_sources s ON s.id = g.source_id
        WHERE g.id = ?
        """,
        (group_id,),
    ).fetchone()
    rules = json.loads(g["rules_json"] or "{}")
    tail_end_shield = bool(rules.get("tail_end_shield", False))
    lifeline_pct = float(rules.get("lifeline_pct", 0.0))

    parcel_rows = conn.execute(
        """
        SELECT p.*, f.name AS owner_name, gpa.farmer_id AS assoc_farmer_id
        FROM group_parcel_associations gpa
        JOIN plots p ON p.id = gpa.parcel_id
        JOIN farmers f ON f.id = gpa.farmer_id
        JOIN borewell_memberships m ON m.group_id = gpa.group_id AND m.farmer_id = gpa.farmer_id AND m.status = 'active'
        WHERE gpa.group_id = ? AND gpa.status = 'active' AND p.status = 'active'
        ORDER BY p.id ASC
        """,
        (group_id,),
    ).fetchall()
    if not parcel_rows:
        raise HTTPException(status_code=400, detail="At least one active parcel association is required.")

    weather = get_weather()
    et0 = float(weather["et0_today_mm"])
    rain = float(weather["rain_next_48h_mm"])
    windows = [tuple(w) for w in json.loads(g["windows_json"])]
    pump_rate_lpm = float(g["capacity_lpm"])
    stock_L = float(g["stock_L"])

    # Scoped fairness history ONLY from this group's previous receipts (new farmers start with 0 debt)
    receipt_rows = conn.execute(
        "SELECT parcel_id, recommended_L, allocated_L, reported_delivered_L FROM allocation_receipts WHERE group_id = ?",
        (group_id,),
    ).fetchall()
    delivery_recs = [
        DeliveryRecord(
            date="prev",
            plot_id=r["parcel_id"],
            requested_L=float(r["recommended_L"]),
            allocated_L=float(r["allocated_L"]),
            delivered_L=float(r["reported_delivered_L"] if r["reported_delivered_L"] is not None else r["allocated_L"]),
        )
        for r in receipt_rows
    ]
    plot_ids = [r["id"] for r in parcel_rows]
    ratios = compute_received_ratios(plot_ids, delivery_recs) if delivery_recs else {pid: 1.0 for pid in plot_ids}
    debts, nudges = compute_debts_and_nudges(ratios, nudge_cap=0.15)

    # Distances only when both source and parcel have geometry
    distances: dict[str, float | None] = {}
    for r in parcel_rows:
        if r["centroid_lat"] is not None and r["centroid_lng"] is not None and g["source_lat"] is not None and g["source_lng"] is not None:
            distances[r["id"]] = haversine_m(g["source_lat"], g["source_lng"], r["centroid_lat"], r["centroid_lng"])
        else:
            distances[r["id"]] = None
    known_dists = [d for d in distances.values() if d is not None]
    max_dist = max(known_dists) if known_dists else 1.0

    weights = {"M": 0.3, "G": 0.25, "C": 0.2, "R": 0.15, "T": 0.1}
    demands: dict[str, float] = {}
    min_allocations: dict[str, float] = {}
    priorities: dict[str, float] = {}
    enriched = []
    for r in parcel_rows:
        pid = r["id"]
        crop = CROPS[r["crop_key"]]
        dist_m = distances[pid]
        loss_frac, conv_factor = (
            compute_conveyance_factor(dist_m, r["conveyance_type"] or "channel", enabled=tail_end_shield)
            if dist_m is not None
            else (0.0, 1.0)
        )
        field_demand_L = plot_demand_litres(float(r["dr_mm"]), r["area_acre"])
        pump_demand_L = round(field_demand_L / conv_factor, 1) if conv_factor > 0 else round(field_demand_L, 1)
        nb = compute_needscore(
            dr_mm=float(r["dr_mm"]),
            crop_key=r["crop_key"],
            soil_key=r["soil_key"],
            stage=r["stage"],
            et0_mm=et0,
            rain_forecast_next_48h_mm=rain,
            days_since_last_irrigation=float(r["days_since_last_irrigation"]),
            weights=weights,
            input_source=r["input_source"] or "default",
            reading_age_hours=r["reading_age_hours"],
        )
        nudge = nudges.get(pid, 0.0)
        priority = compute_priority(nb.score, nudge)
        lifeline_min_L = round(lifeline_pct * pump_demand_L, 1) if crop.is_perennial and lifeline_pct > 0 else 0.0

        demands[pid] = pump_demand_L
        priorities[pid] = priority
        min_allocations[pid] = lifeline_min_L
        enriched.append((r, crop, dist_m, conv_factor, loss_frac, field_demand_L, pump_demand_L, nb, nudge, priority, lifeline_min_L))

    supply_cap = compute_supply_cap_L(windows, pump_rate_lpm, stock_L)
    if scenario == "shortage" and shortage_pct > 0:
        supply_cap = round(supply_cap * (1.0 - shortage_pct / 100.0), 1)
    elif scenario == "power_cut" and cut_window is not None:
        effective_windows = []
        cs, ce = cut_window
        for ws_min, we_min in windows:
            if ce <= ws_min or cs >= we_min:
                effective_windows.append((ws_min, we_min))
            else:
                if ws_min < cs:
                    effective_windows.append((ws_min, cs))
                if ce < we_min:
                    effective_windows.append((ce, we_min))
        windows = effective_windows or windows
        supply_cap = compute_supply_cap_L(windows, pump_rate_lpm, stock_L)

    alloc = allocate_water(demands, priorities, supply_cap, min_allocations_L=min_allocations)
    turns = schedule_turns(alloc, priorities, windows, pump_rate_lpm)

    plots_out = []
    for (r, crop, dist_m, conv_factor, loss_frac, field_demand_L, pump_demand_L, nb, nudge, priority, lifeline_min_L) in enriched:
        pid = r["id"]
        turn = turns[pid]
        litres = float(turn.litres)
        slots = [[round(a, 1), round(b, 1)] for a, b in turn.pieces]
        reason_en, _ = explain_turn(r["crop_key"], nb, nudge, weights)
        plots_out.append(
            {
                "id": pid,
                "farmer_id": r["assoc_farmer_id"],
                "farmer": r["owner_name"],
                "parcel_name": r["farmer"],
                "crop_key": r["crop_key"],
                "crop_en": crop.name_en,
                "stage": r["stage"],
                "area_acre": r["area_acre"],
                "distance_m": round(dist_m, 1) if dist_m is not None else None,
                "has_geometry": bool(r["geometry"]),
                "need": round(nb.score, 3),
                "tier": nb.tier,
                "nudge": round(nudge, 3),
                "priority": round(priority, 3),
                "demand_L": pump_demand_L,
                "litres": round(litres, 1),
                "slots": slots,
                "reason_en": reason_en,
            }
        )

    total_demand = sum(p["demand_L"] for p in plots_out)
    total_alloc = sum(p["litres"] for p in plots_out)
    covered_pct = round(100.0 * total_alloc / total_demand, 1) if total_demand > 0 else 100.0
    plan_payload = {
        "group_id": group_id,
        "session_id": session_id,
        "scenario": scenario,
        "weather_source": weather.get("source", "sample"),
        "et0_today_mm": et0,
        "rain_next_48h_mm": rain,
        "tail_end_shield": tail_end_shield,
        "lifeline_pct": lifeline_pct,
        "supply_summary": {
            "supply_L": supply_cap,
            "total_demand_L": round(total_demand, 1),
            "total_allocated_L": round(total_alloc, 1),
            "covered_pct": covered_pct,
            "pump_rate_lpm": pump_rate_lpm,
            "fairness_gap_pct": compute_fairness_gap(ratios) if delivery_recs else 0.0,
        },
        "plots": plots_out,
    }

    run_id = f"run_{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO allocation_runs (id, group_id, session_id, plan_id, plan_json, created_by_farmer_id, created_at)
        VALUES (?, ?, ?, NULL, ?, ?, ?)
        """,
        (run_id, group_id, session_id, json.dumps(plan_payload), actor_farmer_id, now),
    )

    # Create hash-chained allocation receipts
    prev_row = conn.execute(
        "SELECT entry_hash FROM allocation_receipts WHERE group_id = ? ORDER BY created_at DESC LIMIT 1",
        (group_id,),
    ).fetchone()
    prev_hash = prev_row["entry_hash"] if prev_row else GENESIS_HASH
    for p in plots_out:
        rec_id = f"rcpt_{uuid.uuid4().hex[:10]}"
        entry_hash = compute_delivery_hash(
            prev_hash=prev_hash,
            date=now[:10],
            plot_id=p["id"],
            requested_L=p["demand_L"],
            allocated_L=p["litres"],
            delivered_L=p["litres"],
            note=f"group={group_id};run={run_id}",
        )
        conn.execute(
            """
            INSERT INTO allocation_receipts (
                id, group_id, session_id, allocation_run_id, farmer_id, parcel_id,
                recommended_L, allocated_L, reported_delivered_L, measured_delivered_L,
                prev_hash, entry_hash, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?, ?)
            """,
            (rec_id, group_id, session_id, run_id, p["farmer_id"], p["id"], p["demand_L"], p["litres"], prev_hash, entry_hash, now),
        )
        prev_hash = entry_hash

    return {"id": run_id, "session_id": session_id, "created_at": now, "plan": plan_payload}


@router.get("/api/groups/{group_id}/readiness")
def get_group_readiness(group_id: str, user: dict[str, Any] = Depends(_require_auth_user)):
    conn = get_connection()
    try:
        _require_member(conn, group_id, user["farmer_id"])
        detail = _build_group_detail(conn, group_id, user["farmer_id"])
        members = detail["members"]
        with_parcel = [m for m in members if m["parcel_id"]]
        unmapped = [m["name"] for m in with_parcel if not m["has_geometry"]]
        checks = {
            "has_active_members": len(members) >= 1,
            "has_water_source": bool(detail["source"]["id"]),
            "has_parcel_associations": len(with_parcel) >= 1,
            "capacity_known": detail["source"]["is_capacity_known"],
            "unmapped_parcels": unmapped,
            "ready": len(members) >= 1 and len(with_parcel) >= 1,
        }
        return checks
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/sessions/start")
def start_sharing_session(
    group_id: str,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        readiness = get_group_readiness(group_id, user)
        if not readiness["ready"]:
            raise HTTPException(
                status_code=400,
                detail="Group requires at least one active member with an associated parcel before starting.",
            )
        now = _now_iso()
        session_id = f"ses_{uuid.uuid4().hex[:10]}"
        conn.execute(
            "UPDATE sharing_sessions SET status = 'closed', ended_at = ? WHERE group_id = ? AND status = 'active'",
            (now, group_id),
        )
        conn.execute(
            """
            INSERT INTO sharing_sessions (id, group_id, started_by_farmer_id, status, snapshot_json, readiness_json, started_at)
            VALUES (?, ?, ?, 'active', ?, ?, ?)
            """,
            (session_id, group_id, user["farmer_id"], json.dumps({"started_by": user["farmer_id"]}), json.dumps(readiness), now),
        )
        conn.execute("UPDATE borewell_groups SET status = 'active' WHERE id = ?", (group_id,))
        _run_group_allocation(conn, group_id, session_id, user["farmer_id"], scenario="normal")
        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "sharing_session_started",
            f"{user['name']} started a shared water session & generated allocation",
            {"session_id": session_id},
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/replan")
def replan_group_session(
    group_id: str,
    req: GroupReplanRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        ses = conn.execute(
            "SELECT id FROM sharing_sessions WHERE group_id = ? AND status = 'active' ORDER BY started_at DESC LIMIT 1",
            (group_id,),
        ).fetchone()
        if not ses:
            raise HTTPException(status_code=400, detail="Start a water-sharing session before replanning.")

        if req.type == "shortage":
            _run_group_allocation(
                conn, group_id, ses["id"], user["farmer_id"], scenario="shortage", shortage_pct=float(req.params.get("pct", 30))
            )
        elif req.type == "power_cut":
            _run_group_allocation(
                conn,
                group_id,
                ses["id"],
                user["farmer_id"],
                scenario="power_cut",
                cut_window=(int(req.params.get("cut_start_min", 480)), int(req.params.get("cut_end_min", 510))),
            )
        else:
            _run_group_allocation(conn, group_id, ses["id"], user["farmer_id"], scenario="normal")

        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "replanning_completed", f"Water plan updated ({req.type})"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 6. Group Sabha Mode & Soil Observations
# ---------------------------------------------------------------------------


@router.post("/api/groups/{group_id}/sabha/open")
def open_group_sabha(
    group_id: str,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        run = conn.execute(
            "SELECT id FROM allocation_runs WHERE group_id = ? ORDER BY created_at DESC LIMIT 1",
            (group_id,),
        ).fetchone()
        if not run:
            raise HTTPException(status_code=400, detail="Generate an allocation before opening Sabha voting.")
        members = conn.execute(
            "SELECT farmer_id FROM borewell_memberships WHERE group_id = ? AND status = 'active'",
            (group_id,),
        ).fetchall()
        eligible_ids = [m["farmer_id"] for m in members]
        quorum_req = compute_quorum(len(eligible_ids))
        sabha_id = f"sab_{uuid.uuid4().hex[:10]}"
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO sabha_sessions (id, group_id, allocation_run_id, status, eligible_farmer_ids_json, quorum_required, opened_by_farmer_id, opened_at)
            VALUES (?, ?, ?, 'open', ?, ?, ?, ?)
            """,
            (sabha_id, group_id, run["id"], json.dumps(eligible_ids), quorum_req, user["farmer_id"], now),
        )
        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "sabha_session_started", f"Sabha session opened (quorum {quorum_req})"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/sabha/{sabha_id}/vote")
def submit_group_sabha_vote(
    group_id: str,
    sabha_id: str,
    req: GroupSabhaVoteRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_member(conn, group_id, user["farmer_id"])
        sabha = conn.execute(
            "SELECT * FROM sabha_sessions WHERE id = ? AND group_id = ?",
            (sabha_id, group_id),
        ).fetchone()
        if not sabha or sabha["status"] != "open":
            raise HTTPException(status_code=400, detail="Sabha session is not open.")
        eligible = json.loads(sabha["eligible_farmer_ids_json"])
        if user["farmer_id"] not in eligible:
            raise HTTPException(status_code=403, detail="You are not in the frozen eligible member list for this Sabha.")
        if conn.execute(
            "SELECT 1 FROM sabha_votes WHERE sabha_session_id = ? AND farmer_id = ?",
            (sabha_id, user["farmer_id"]),
        ).fetchone():
            raise HTTPException(status_code=409, detail="Duplicate vote prevented: you have already voted in this Sabha.")

        conn.execute(
            """
            INSERT INTO sabha_votes (id, sabha_session_id, farmer_id, vote, concern, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (f"svt_{uuid.uuid4().hex[:10]}", sabha_id, user["farmer_id"], req.vote, req.concern.strip(), _now_iso()),
        )
        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "sabha_vote_submitted", f"{user['name']} voted {req.vote}"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/sabha/{sabha_id}/confirm")
def confirm_group_sabha(
    group_id: str,
    sabha_id: str,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_coordinator(conn, group_id, user["farmer_id"])
        sabha = conn.execute(
            "SELECT * FROM sabha_sessions WHERE id = ? AND group_id = ?",
            (sabha_id, group_id),
        ).fetchone()
        if not sabha or sabha["status"] != "open":
            raise HTTPException(status_code=400, detail="Sabha session is not open.")
        agree_count = conn.execute(
            "SELECT COUNT(*) AS c FROM sabha_votes WHERE sabha_session_id = ? AND vote = 'agree'",
            (sabha_id,),
        ).fetchone()["c"]
        if agree_count < sabha["quorum_required"]:
            raise HTTPException(
                status_code=409,
                detail=f"Quorum not reached ({agree_count}/{sabha['quorum_required']}).",
            )
        conn.execute(
            "UPDATE sabha_sessions SET status = 'confirmed', confirmed_at = ? WHERE id = ?",
            (_now_iso(), sabha_id),
        )
        ws_evt, _ = _record_group_event(
            conn, group_id, user["farmer_id"], "decision_confirmed", "Sabha decision explicitly confirmed by coordinator"
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/soil-observations")
def submit_group_soil_observation(
    group_id: str,
    req: GroupSoilObservationRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    conn = get_connection()
    try:
        _require_member(conn, group_id, user["farmer_id"])
        assoc = conn.execute(
            """
            SELECT p.* FROM group_parcel_associations gpa
            JOIN plots p ON p.id = gpa.parcel_id
            WHERE gpa.group_id = ? AND gpa.parcel_id = ? AND gpa.farmer_id = ? AND gpa.status = 'active'
            """,
            (group_id, req.parcel_id, user["farmer_id"]),
        ).fetchone()
        if not assoc:
            raise HTTPException(status_code=403, detail="You can only submit soil observations for your own group parcel.")

        dr_mm, input_source, conf = soil_input_to_depletion(
            crop_key=assoc["crop_key"],
            soil_key=assoc["soil_key"],
            choice=req.choice,
            probe_moisture_pct=None,
        )
        now = _now_iso()
        conn.execute(
            "UPDATE plots SET dr_mm = ?, input_source = ?, reading_age_hours = 0, updated_at = ? WHERE id = ?",
            (dr_mm, input_source, now, req.parcel_id),
        )
        conn.execute(
            "INSERT INTO soil_updates (plot_id, choice, probe_pct, dr_mm, confidence, created_at) VALUES (?, ?, NULL, ?, ?, ?)",
            (req.parcel_id, req.choice, dr_mm, conf, now),
        )
        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "soil_observation_submitted",
            f"{user['name']} updated soil observation ({req.choice.replace('_', ' ')}) for {assoc['farmer']}",
            {"parcel_id": req.parcel_id, "choice": req.choice, "dr_mm": dr_mm},
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 7. Real Parcel Geometry, Soil Profiles, Deliveries, Activity & Sahay Reports
# ---------------------------------------------------------------------------


class ParcelGeometryUpdateRequest(BaseModel):
    geometry: dict[str, Any]


class SoilProfileCreateRequest(BaseModel):
    parcel_id: str = Field(..., min_length=1)
    soil_type: str = Field(..., min_length=1, max_length=64)
    soil_texture: str = ""
    test_date: str = ""
    ph: float | None = Field(default=None, ge=0.0, le=14.0)
    ec: float | None = Field(default=None, ge=0.0)
    organic_carbon: float | None = Field(default=None, ge=0.0, le=100.0)
    nitrogen: float | None = Field(default=None, ge=0.0)
    phosphorus: float | None = Field(default=None, ge=0.0)
    potassium: float | None = Field(default=None, ge=0.0)
    notes: str = ""


class DeliveryRecordUpdateRequest(BaseModel):
    delivery_type: str = Field(..., pattern="^(reported|measured)$")
    litres: float = Field(..., ge=0.0, le=5000000.0)
    note: str = ""


@router.patch("/api/groups/my-parcels/{parcel_id}/geometry")
def update_my_parcel_geometry(
    parcel_id: str,
    req: ParcelGeometryUpdateRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Save GeoJSON polygon geometry for a farmer's own parcel and broadcast to linked groups."""
    conn = get_connection()
    try:
        owned = conn.execute(
            "SELECT id, farmer FROM plots WHERE id = ? AND farmer_id = ? AND status = 'active'",
            (parcel_id, user["farmer_id"]),
        ).fetchone()
        if not owned:
            raise HTTPException(status_code=403, detail="You can only update geometry for your own parcel.")

        raw_ring = (req.geometry.get("coordinates") or [[]])[0]
        ok, err, closed_ring = validate_polygon(raw_ring)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Invalid GeoJSON polygon: {err}")

        clean_geom = {"type": "Polygon", "coordinates": [closed_ring]}
        c_lng, c_lat = centroid_lnglat(closed_ring)
        now = _now_iso()

        conn.execute(
            """
            UPDATE plots
            SET geometry = ?, centroid_lat = ?, centroid_lng = ?, geometry_source = 'user',
                distance_source = 'geometry', updated_at = ?
            WHERE id = ?
            """,
            (json.dumps(clean_geom), c_lat, c_lng, now, parcel_id),
        )
        conn.commit()

        groups = conn.execute(
            "SELECT group_id FROM group_parcel_associations WHERE parcel_id = ? AND status = 'active'",
            (parcel_id,),
        ).fetchall()
        for g in groups:
            ws_evt, _ = _record_group_event(
                conn,
                g["group_id"],
                user["farmer_id"],
                "parcel_updated",
                f"{user['name']} mapped parcel geometry for {owned['farmer']}",
                {"parcel_id": parcel_id},
            )
            _schedule_group_broadcast(background_tasks, g["group_id"], ws_evt)

        return {"id": parcel_id, "has_geometry": True, "centroid": {"lat": c_lat, "lng": c_lng}}
    finally:
        conn.close()


@router.get("/api/groups/{group_id}/soil-profiles")
def list_group_soil_profiles(
    group_id: str, user: dict[str, Any] = Depends(_require_auth_user)
):
    """List persisted soil profiles and soil observations for active parcels in this group."""
    conn = get_connection()
    try:
        _require_member(conn, group_id, user["farmer_id"])
        profiles = conn.execute(
            """
            SELECT sp.*, p.farmer AS parcel_name, f.name AS farmer_name
            FROM soil_profiles sp
            JOIN group_parcel_associations gpa ON gpa.parcel_id = sp.parcel_id AND gpa.group_id = ? AND gpa.status = 'active'
            JOIN plots p ON p.id = sp.parcel_id
            JOIN farmers f ON f.id = sp.farmer_id
            ORDER BY sp.updated_at DESC
            """,
            (group_id,),
        ).fetchall()
        observations = conn.execute(
            """
            SELECT su.*, p.farmer AS parcel_name, p.farmer_id
            FROM soil_updates su
            JOIN group_parcel_associations gpa ON gpa.parcel_id = su.plot_id AND gpa.group_id = ? AND gpa.status = 'active'
            JOIN plots p ON p.id = su.plot_id
            ORDER BY su.created_at DESC
            LIMIT 50
            """,
            (group_id,),
        ).fetchall()
        return {
            "soil_profiles": [dict(r) for r in profiles],
            "observations": [dict(r) for r in observations],
        }
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/soil-profiles", status_code=201)
def create_group_soil_profile(
    group_id: str,
    req: SoilProfileCreateRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Save a farmer-entered soil test/profile for their own parcel in the group."""
    conn = get_connection()
    try:
        _require_member(conn, group_id, user["farmer_id"])
        assoc = conn.execute(
            """
            SELECT p.id, p.farmer FROM group_parcel_associations gpa
            JOIN plots p ON p.id = gpa.parcel_id
            WHERE gpa.group_id = ? AND gpa.parcel_id = ? AND gpa.farmer_id = ? AND gpa.status = 'active'
            """,
            (group_id, req.parcel_id, user["farmer_id"]),
        ).fetchone()
        if not assoc:
            raise HTTPException(status_code=403, detail="You can only add soil profiles for your own group parcel.")

        sp_id = f"soil_{uuid.uuid4().hex[:10]}"
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO soil_profiles (
                id, parcel_id, farmer_id, soil_type, soil_texture, test_date,
                ph, ec, organic_carbon, nitrogen, phosphorus, potassium, notes, source, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'farmer_entry', ?, ?)
            """,
            (
                sp_id,
                req.parcel_id,
                user["farmer_id"],
                req.soil_type.strip(),
                req.soil_texture.strip(),
                req.test_date.strip(),
                req.ph,
                req.ec,
                req.organic_carbon,
                req.nitrogen,
                req.phosphorus,
                req.potassium,
                req.notes.strip(),
                now,
                now,
            ),
        )
        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "soil_profile_saved",
            f"{user['name']} recorded soil test profile for {assoc['farmer']}",
            {"parcel_id": req.parcel_id, "soil_profile_id": sp_id},
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return {"id": sp_id, "parcel_id": req.parcel_id, "created_at": now}
    finally:
        conn.close()


@router.post("/api/groups/{group_id}/receipts/{receipt_id}/delivery")
def record_actual_delivery(
    group_id: str,
    receipt_id: str,
    req: DeliveryRecordUpdateRequest,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Record reported or measured water delivery without overwriting recommended/allocated litres."""
    conn = get_connection()
    try:
        mem = _require_member(conn, group_id, user["farmer_id"])
        rec = conn.execute(
            "SELECT * FROM allocation_receipts WHERE id = ? AND group_id = ?",
            (receipt_id, group_id),
        ).fetchone()
        if not rec:
            raise HTTPException(status_code=404, detail="Allocation receipt not found.")
        if mem["role"] != "coordinator" and rec["farmer_id"] != user["farmer_id"]:
            raise HTTPException(status_code=403, detail="Only the coordinator or parcel owner can record delivery.")

        now = _now_iso()
        if req.delivery_type == "measured":
            conn.execute(
                """
                UPDATE allocation_receipts
                SET measured_delivered_L = ?, delivery_note = ?, delivery_recorded_by = ?, delivery_recorded_at = ?
                WHERE id = ?
                """,
                (req.litres, req.note.strip(), user["farmer_id"], now, receipt_id),
            )
        else:
            conn.execute(
                """
                UPDATE allocation_receipts
                SET reported_delivered_L = ?, delivery_note = ?, delivery_recorded_by = ?, delivery_recorded_at = ?
                WHERE id = ?
                """,
                (req.litres, req.note.strip(), user["farmer_id"], now, receipt_id),
            )

        ws_evt, _ = _record_group_event(
            conn,
            group_id,
            user["farmer_id"],
            "delivery_recorded",
            f"{user['name']} recorded {req.delivery_type} delivery ({round(req.litres)} L)",
            {"receipt_id": receipt_id, "delivery_type": req.delivery_type, "litres": req.litres},
        )
        _schedule_group_broadcast(background_tasks, group_id, ws_evt)
        return _build_group_detail(conn, group_id, user["farmer_id"])
    finally:
        conn.close()


@router.get("/api/groups/{group_id}/events")
def list_group_events_paginated(
    group_id: str,
    limit: int = 20,
    offset: int = 0,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Return paginated real audit events for the borewell group."""
    conn = get_connection()
    try:
        _require_member(conn, group_id, user["farmer_id"])
        safe_limit = max(1, min(100, limit))
        safe_offset = max(0, offset)
        total = conn.execute(
            "SELECT COUNT(*) AS c FROM group_events WHERE group_id = ?", (group_id,)
        ).fetchone()["c"]
        rows = conn.execute(
            """
            SELECT ge.*, f.name AS actor_name
            FROM group_events ge
            LEFT JOIN farmers f ON f.id = ge.actor_farmer_id
            WHERE ge.group_id = ?
            ORDER BY ge.created_at DESC
            LIMIT ? OFFSET ?
            """,
            (group_id, safe_limit, safe_offset),
        ).fetchall()
        return {"total": total, "limit": safe_limit, "offset": safe_offset, "events": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.get("/api/groups/my/notifications")
def get_my_notifications(user: dict[str, Any] = Depends(_require_auth_user)):
    """Return real notifications derived from the user's borewell group events and pending coordinator requests."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT ge.*, g.name AS group_name
            FROM group_events ge
            JOIN borewell_memberships bm ON bm.group_id = ge.group_id AND bm.farmer_id = ? AND bm.status = 'active'
            JOIN borewell_groups g ON g.id = ge.group_id
            ORDER BY ge.created_at DESC
            LIMIT 30
            """,
            (user["farmer_id"],),
        ).fetchall()
        return {"notifications": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.get("/api/groups/my/report")
def get_my_farm_report(user: dict[str, Any] = Depends(_require_auth_user)):
    """Generate a factual farm, parcel, soil, and water allocation report from persisted DB records."""
    conn = get_connection()
    try:
        parcels = conn.execute(
            "SELECT id, farmer, crop_key, area_acre, soil_key, stage, dr_mm, geometry, updated_at FROM plots WHERE farmer_id = ? AND status = 'active'",
            (user["farmer_id"],),
        ).fetchall()
        soil_profiles = conn.execute(
            "SELECT * FROM soil_profiles WHERE farmer_id = ? ORDER BY updated_at DESC",
            (user["farmer_id"],),
        ).fetchall()
        receipts = conn.execute(
            """
            SELECT ar.*, g.name AS group_name
            FROM allocation_receipts ar
            JOIN borewell_groups g ON g.id = ar.group_id
            WHERE ar.farmer_id = ?
            ORDER BY ar.created_at DESC
            LIMIT 50
            """,
            (user["farmer_id"],),
        ).fetchall()
        return {
            "generated_at": _now_iso(),
            "farmer_id": user["farmer_id"],
            "farmer_name": user["name"],
            "parcels": [
                {
                    "id": p["id"],
                    "name": p["farmer"],
                    "crop_key": p["crop_key"],
                    "area_acre": p["area_acre"],
                    "soil_key": p["soil_key"],
                    "stage": p["stage"],
                    "dr_mm": p["dr_mm"],
                    "has_geometry": bool(p["geometry"]),
                    "updated_at": p["updated_at"],
                }
                for p in parcels
            ],
            "soil_profiles": [dict(s) for s in soil_profiles],
            "allocation_receipts": [dict(r) for r in receipts],
        }
    finally:
        conn.close()


class VasudhaSyncRecordItem(BaseModel):
    record_id: str
    status: str = ""
    owner_name: str = ""
    survey_number: str = ""
    area_acres: float = 1.0
    crop_key: str = "ragi"
    soil_key: str = "red_loam"
    geometry: dict[str, Any] | None = None


class VasudhaSyncRequest(BaseModel):
    group_id: str | None = None
    records: list[VasudhaSyncRecordItem] = Field(default_factory=list)


@router.post("/api/groups/sync-vasudha-records")
def sync_vasudha_verified_records(
    req: VasudhaSyncRequest,
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Idempotently sync admin-verified VasudhaMithra land records (with GIS geometry) into NeerNeeti."""
    verified_items = [r for r in req.records if str(r.status).lower() in {"validated", "verified", "approved"}]
    if not verified_items:
        return {"synced_count": 0, "group_id": req.group_id}

    conn = get_connection()
    try:
        now = _now_iso()
        synced_ids: list[str] = []
        first_lat: float | None = None
        first_lng: float | None = None

        for item in verified_items:
            parcel_id = f"VM_{hashlib.sha256(item.record_id.encode('utf-8')).hexdigest()[:10].upper()}"
            geom_json = None
            c_lat = None
            c_lng = None
            geom_source = "unmapped"
            if item.geometry and isinstance(item.geometry, dict) and item.geometry.get("coordinates"):
                raw_ring = item.geometry["coordinates"][0]
                ok, _, closed_ring = validate_polygon(raw_ring)
                if ok:
                    geom_json = json.dumps({"type": "Polygon", "coordinates": [closed_ring]})
                    c_lng, c_lat = centroid_lnglat(closed_ring)
                    geom_source = "vasudhamithra_verified"
                    if first_lat is None:
                        first_lat, first_lng = c_lat, c_lng

            crop_k = item.crop_key if item.crop_key in CROPS else "ragi"
            soil_k = item.soil_key if item.soil_key in SOILS else "red_loam"
            area_val = max(0.1, min(100.0, float(item.area_acres or 1.0)))
            dr_mm = round(compute_raw_mm(crop_k, soil_k) * 0.5, 2)
            label = (
                f"{item.owner_name.strip()} · Sy. {item.survey_number.strip()}"
                if item.owner_name.strip() and item.survey_number.strip()
                else (item.owner_name.strip() or f"Sy. {item.survey_number.strip() or item.record_id[:8]}")
            )

            existing = conn.execute("SELECT id FROM plots WHERE id = ?", (parcel_id,)).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE plots
                    SET farmer = ?, area_acre = ?, geometry = COALESCE(?, geometry),
                        centroid_lat = COALESCE(?, centroid_lat), centroid_lng = COALESCE(?, centroid_lng),
                        geometry_source = CASE WHEN ? IS NOT NULL THEN ? ELSE geometry_source END,
                        distance_source = CASE WHEN ? IS NOT NULL THEN 'geometry' ELSE distance_source END,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (label, area_val, geom_json, c_lat, c_lng, geom_json, geom_source, geom_json, now, parcel_id),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO plots (
                        id, farmer, crop_key, area_acre, soil_key, stage, dr_mm,
                        days_since_last_irrigation, input_source, reading_age_hours,
                        updated_at, geometry, centroid_lat, centroid_lng, distance_m,
                        conveyance_type, geometry_source, farmer_id, status, distance_source
                    )
                    VALUES (?, ?, ?, ?, ?, 'development', ?, 2, 'default', 48, ?, ?, ?, ?, NULL, 'channel', ?, ?, 'active', ?)
                    """,
                    (
                        parcel_id,
                        label,
                        crop_k,
                        area_val,
                        soil_k,
                        dr_mm,
                        now,
                        geom_json,
                        c_lat,
                        c_lng,
                        geom_source,
                        user["farmer_id"],
                        "geometry" if geom_json else "unmapped",
                    ),
                )
            synced_ids.append(parcel_id)

        # Ensure user has an active borewell group (reuse requested group_id or first active group, or create one)
        target_gid = req.group_id
        if target_gid:
            mem = conn.execute(
                "SELECT 1 FROM borewell_memberships WHERE group_id = ? AND farmer_id = ? AND status = 'active'",
                (target_gid, user["farmer_id"]),
            ).fetchone()
            if not mem:
                target_gid = None

        if not target_gid:
            first_mem = conn.execute(
                "SELECT group_id FROM borewell_memberships WHERE farmer_id = ? AND status = 'active' ORDER BY joined_at ASC LIMIT 1",
                (user["farmer_id"],),
            ).fetchone()
            target_gid = first_mem["group_id"] if first_mem else None

        if not target_gid:
            source_id = f"src_{uuid.uuid4().hex[:10]}"
            target_gid = f"grp_{uuid.uuid4().hex[:10]}"
            conn.execute(
                """
                INSERT INTO borewell_sources (id, name, lat, lng, capacity_lpm, stock_L, windows_json, is_capacity_known, created_by_farmer_id, created_at)
                VALUES (?, 'Shared Borewell 01', ?, ?, 300.0, 108000.0, '[[360,600],[1080,1200]]', 1, ?, ?)
                """,
                (source_id, first_lat, first_lng, user["farmer_id"], now),
            )
            conn.execute(
                """
                INSERT INTO borewell_groups (id, name, description, location_label, source_id, coordinator_farmer_id, status, rules_json, max_members, created_at)
                VALUES (?, 'Verified Land Borewell Group', 'Auto-linked from verified Vasudha Mithra land records', 'Karnataka', ?, ?, 'accepting', '{"tail_end_shield": true, "lifeline_pct": 0.0}', 50, ?)
                """,
                (target_gid, source_id, user["farmer_id"], now),
            )
            conn.execute(
                """
                INSERT INTO borewell_memberships (id, group_id, farmer_id, role, status, joined_at)
                VALUES (?, ?, ?, 'coordinator', 'active', ?)
                """,
                (f"mem_{uuid.uuid4().hex[:10]}", target_gid, user["farmer_id"], now),
            )
        elif first_lat is not None and first_lng is not None:
            # Update source coordinates if currently unset so Jala-Naksha map centers cleanly
            conn.execute(
                """
                UPDATE borewell_sources
                SET lat = COALESCE(lat, ?), lng = COALESCE(lng, ?)
                WHERE id = (SELECT source_id FROM borewell_groups WHERE id = ?)
                """,
                (first_lat, first_lng, target_gid),
            )

        for pid in synced_ids:
            conn.execute(
                """
                INSERT INTO group_parcel_associations (id, group_id, farmer_id, parcel_id, status, associated_at)
                VALUES (?, ?, ?, ?, 'active', ?)
                ON CONFLICT(group_id, parcel_id) DO UPDATE SET status = 'active'
                """,
                (f"gpa_{uuid.uuid4().hex[:10]}", target_gid, user["farmer_id"], pid, now),
            )

        conn.commit()
        return {"synced_count": len(synced_ids), "parcel_ids": synced_ids, "group_id": target_gid}
    finally:
        conn.close()


@router.post("/api/groups/seed-demo", status_code=201)
def seed_demo_borewell_group(
    user: dict[str, Any] = Depends(_require_auth_user),
):
    """Create a clearly-labelled synthetic Demo Borewell Group with mapped parcels, allocation, Sabha, and soil data."""
    conn = get_connection()
    try:
        now = _now_iso()
        # Check if user already has a Demo group
        existing = conn.execute(
            """
            SELECT g.id FROM borewell_groups g
            JOIN borewell_memberships bm ON bm.group_id = g.id
            WHERE bm.farmer_id = ? AND bm.status = 'active' AND g.name LIKE '%(Demo)%'
            LIMIT 1
            """,
            (user["farmer_id"],),
        ).fetchone()
        if existing:
            return _build_group_detail(conn, existing["id"], user["farmer_id"])

        # Create 2 synthetic neighbour farmers
        demo_farmers = [
            ("frm_demo_lakshmi", "Lakshmi (Demo)", "9000000101"),
            ("frm_demo_basavaraj", "Basavaraj (Demo)", "9000000102"),
        ]
        for fid, fname, fphone in demo_farmers:
            if not conn.execute("SELECT 1 FROM farmers WHERE id = ?", (fid,)).fetchone():
                conn.execute(
                    "INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at) VALUES (?, ?, ?, ?, 'farmer', 'active', 'synthetic_demo', ?)",
                    (fid, fname, fphone, hash_pin("demo1234"), now),
                )

        # Create source & group centered in Mandya/Davanagere farmland
        src_id = f"src_{uuid.uuid4().hex[:10]}"
        gid = f"grp_{uuid.uuid4().hex[:10]}"
        conn.execute(
            """
            INSERT INTO borewell_sources (id, name, lat, lng, capacity_lpm, stock_L, windows_json, is_capacity_known, created_by_farmer_id, created_at)
            VALUES (?, 'Shared Borewell 01 (Demo)', 12.5258, 76.8917, 300.0, 108000.0, '[[360,600],[1080,1200]]', 1, ?, ?)
            """,
            (src_id, user["farmer_id"], now),
        )
        conn.execute(
            """
            INSERT INTO borewell_groups (id, name, description, location_label, source_id, coordinator_farmer_id, status, rules_json, max_members, created_at)
            VALUES (?, 'Green Valley Borewell Network (Demo)', 'Synthetic demo group for testing maps, allocation, Sabha, and soil intelligence.', 'Mandya, Karnataka', ?, ?, 'accepting', '{"tail_end_shield": true, "lifeline_pct": 0.15}', 30, ?)
            """,
            (gid, src_id, user["farmer_id"], now),
        )

        # Add coordinator + 2 demo members
        for fid, role in [(user["farmer_id"], "coordinator"), ("frm_demo_lakshmi", "member"), ("frm_demo_basavaraj", "member")]:
            conn.execute(
                "INSERT INTO borewell_memberships (id, group_id, farmer_id, role, status, joined_at) VALUES (?, ?, ?, ?, 'active', ?)",
                (f"mem_{uuid.uuid4().hex[:10]}", gid, fid, role, now),
            )

        demo_parcels = [
            (
                user["farmer_id"],
                "Sy. 142/3A (Your Demo Plot)",
                "ragi",
                1.5,
                "red_loam",
                "mid",
                [[[76.8913, 12.5255], [76.8919, 12.5255], [76.8919, 12.5260], [76.8913, 12.5260], [76.8913, 12.5255]]],
            ),
            (
                "frm_demo_lakshmi",
                "Sy. 142/4B (Demo)",
                "paddy",
                1.2,
                "red_loam",
                "mid",
                [[[76.8922, 12.5259], [76.8928, 12.5259], [76.8928, 12.5264], [76.8922, 12.5264], [76.8922, 12.5259]]],
            ),
            (
                "frm_demo_basavaraj",
                "Sy. 143/1 (Tail-End Demo)",
                "areca",
                1.8,
                "black_clay",
                "development",
                [[[76.8932, 12.5265], [76.8939, 12.5265], [76.8939, 12.5271], [76.8932, 12.5271], [76.8932, 12.5265]]],
            ),
        ]

        user_parcel_id = None
        for fid, pname, ckey, area, skey, stage, coords in demo_parcels:
            pid = f"DEMO_{uuid.uuid4().hex[:8].upper()}"
            if fid == user["farmer_id"]:
                user_parcel_id = pid
            ring = coords[0]
            c_lng, c_lat = centroid_lnglat(ring)
            dr_mm = round(compute_raw_mm(ckey, skey) * 0.6, 2)
            conn.execute(
                """
                INSERT INTO plots (
                    id, farmer, crop_key, area_acre, soil_key, stage, dr_mm,
                    days_since_last_irrigation, input_source, reading_age_hours,
                    updated_at, geometry, centroid_lat, centroid_lng, distance_m,
                    conveyance_type, geometry_source, farmer_id, status, distance_source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 3, 'demo', 12, ?, ?, ?, ?, NULL, 'channel', 'demo', ?, 'active', 'geometry')
                """,
                (pid, pname, ckey, area, skey, stage, dr_mm, now, json.dumps({"type": "Polygon", "coordinates": coords}), c_lat, c_lng, fid),
            )
            conn.execute(
                "INSERT INTO group_parcel_associations (id, group_id, farmer_id, parcel_id, status, associated_at) VALUES (?, ?, ?, ?, 'active', ?)",
                (f"gpa_{uuid.uuid4().hex[:10]}", gid, fid, pid, now),
            )

        # Add a soil profile for user's demo parcel
        if user_parcel_id:
            conn.execute(
                """
                INSERT INTO soil_profiles (id, parcel_id, farmer_id, soil_type, soil_texture, test_date, ph, ec, organic_carbon, nitrogen, phosphorus, potassium, notes, source, created_at, updated_at)
                VALUES (?, ?, ?, 'Red Loam', 'Sandy Clay Loam', ?, 6.6, 0.35, 0.62, 240.0, 14.0, 150.0, 'Simulated demo soil test profile', 'simulated_demo', ?, ?)
                """,
                (f"soil_{uuid.uuid4().hex[:10]}", user_parcel_id, user["farmer_id"], now[:10], now, now),
            )

        # Start sharing session & allocation + open Sabha
        ses_id = f"ses_{uuid.uuid4().hex[:10]}"
        conn.execute(
            "INSERT INTO sharing_sessions (id, group_id, started_by_farmer_id, status, snapshot_json, readiness_json, started_at) VALUES (?, ?, ?, 'active', '{}', '{\"ready\":true}', ?)",
            (ses_id, gid, user["farmer_id"], now),
        )
        run = _run_group_allocation(conn, gid, ses_id, user["farmer_id"], scenario="normal")
        conn.execute(
            "INSERT INTO sabha_sessions (id, group_id, allocation_run_id, status, eligible_farmer_ids_json, quorum_required, opened_by_farmer_id, opened_at) VALUES (?, ?, ?, 'open', ?, 2, ?, ?)",
            (f"sab_{uuid.uuid4().hex[:10]}", gid, run["id"], json.dumps([user["farmer_id"], "frm_demo_lakshmi", "frm_demo_basavaraj"]), user["farmer_id"], now),
        )
        _record_group_event(conn, gid, user["farmer_id"], "demo_seeded", "Loaded synthetic demo borewell group with 3 mapped parcels")
        return _build_group_detail(conn, gid, user["farmer_id"])
    finally:
        conn.close()
