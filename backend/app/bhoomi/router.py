"""FastAPI router for Bhoomi Land Intelligence (OCR, extraction, GIS, and verification)."""

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any, Literal
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel

from app.auth import hash_pin
from app.db import get_connection, init_db
from app.engine.crops import CROPS, SOILS, STAGES, compute_raw_mm
from app.engine.geo import centroid_lnglat, haversine_m, validate_polygon
from app.seed import seed_if_empty
from app.ws import build_event, next_event_version, ws_manager

from .engine import (
    compute_audit_hash,
    extract_and_validate_land_record,
    generate_verification_token,
    lookup_gis_parcel,
    run_document_ocr,
    verify_record_token,
)
from .field_extractor import parse_area_to_acres

router = APIRouter(prefix="/api/bhoomi", tags=["bhoomi"])

GENESIS_LAND_HASH = "0" * 64


def get_db():
    conn = get_connection()
    init_db(conn)
    seed_if_empty(conn)
    try:
        yield conn
    finally:
        conn.close()


def _append_audit(conn: sqlite3.Connection, record_id: str, action: str, payload: dict[str, Any]) -> str:
    last = conn.execute("SELECT entry_hash FROM land_audit_logs ORDER BY id DESC LIMIT 1").fetchone()
    prev_hash = str(last["entry_hash"]) if last else GENESIS_LAND_HASH
    now_iso = datetime.now(timezone.utc).isoformat()
    payload_json = json.dumps(payload, sort_keys=True)
    entry_hash = compute_audit_hash(prev_hash, record_id, action, payload_json, now_iso)
    conn.execute(
        """
        INSERT INTO land_audit_logs (record_id, action, payload_json, prev_hash, entry_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (record_id, action, payload_json, prev_hash, entry_hash, now_iso),
    )
    return entry_hash


class VerifyRecordBody(BaseModel):
    decision: Literal["VERIFIED", "REJECTED"]
    fields: dict[str, Any] | None = None


@router.get("/records")
def list_land_records(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    rows = conn.execute("SELECT * FROM land_records ORDER BY created_at DESC").fetchall()
    records = []
    for r in rows:
        records.append(
            {
                "id": r["id"],
                "farmer_id": r["farmer_id"],
                "plot_id": r["plot_id"],
                "filename": r["filename"],
                "language": r["language"],
                "ocr_provider": r["ocr_provider"],
                "ocr_confidence": r["ocr_confidence"],
                "raw_text": r["raw_text"],
                "fields": json.loads(r["fields_json"]),
                "validation": json.loads(r["validation_json"]),
                "gis_parcel": json.loads(r["gis_json"]) if r["gis_json"] else None,
                "status": r["status"],
                "verification_token": r["verification_token"],
                "created_at": r["created_at"],
                "verified_at": r["verified_at"],
            }
        )
    pending_count = sum(1 for rec in records if rec["status"] == "PENDING_REVIEW")
    return {"records": records, "pending_count": pending_count, "total_count": len(records)}


@router.post("/upload")
async def upload_land_document(
    document: UploadFile = File(...),
    language: str = Form("en"),
    farmer_id: str | None = Form(None),
    plot_id: str | None = Form(None),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    file_bytes = await document.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Empty document")
    if len(file_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Document exceeds 10 MB limit")

    record_id = f"LR-{uuid.uuid4().hex[:8].upper()}"
    filename = document.filename or "document.png"
    ocr = run_document_ocr(file_bytes, filename, language_hint=language)
    raw_text = ocr.get("raw_text", "") if ocr.get("ok") else ""

    extracted = extract_and_validate_land_record(raw_text, record_id=record_id, language=language)
    status = "PENDING_REVIEW" if ocr.get("ok") else "OCR_UNAVAILABLE"
    now_iso = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """
        INSERT INTO land_records (
            id, farmer_id, plot_id, filename, language, ocr_provider, ocr_confidence,
            raw_text, fields_json, validation_json, gis_json, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record_id,
            farmer_id,
            plot_id,
            filename,
            language,
            ocr.get("provider", "unknown"),
            float(ocr.get("confidence", 0.0)),
            raw_text,
            json.dumps(extracted["fields"]),
            json.dumps(extracted["validation"]),
            json.dumps(extracted["gis_parcel"]) if extracted["gis_parcel"] else None,
            status,
            now_iso,
        ),
    )
    audit_hash = _append_audit(
        conn,
        record_id,
        "UPLOAD_EXTRACTED",
        {"status": status, "ocr_provider": ocr.get("provider"), "filename": filename},
    )
    conn.commit()
    return {
        "id": record_id,
        "status": status,
        "ocr": ocr,
        "fields": extracted["fields"],
        "confidence_per_field": extracted["confidence_per_field"],
        "validation": extracted["validation"],
        "gis_parcel": extracted["gis_parcel"],
        "audit_hash": audit_hash,
    }


@router.post("/records/{record_id}/verify")
def verify_land_record(
    record_id: str,
    body: VerifyRecordBody,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM land_records WHERE id = ?", (record_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Land record not found")

    fields = body.fields if body.fields is not None else json.loads(row["fields_json"])
    now_iso = datetime.now(timezone.utc).isoformat()
    token = generate_verification_token(record_id) if body.decision == "VERIFIED" else None

    conn.execute(
        """
        UPDATE land_records
        SET fields_json = ?, status = ?, verification_token = ?, verified_at = ?
        WHERE id = ?
        """,
        (json.dumps(fields), body.decision, token, now_iso, record_id),
    )
    audit_hash = _append_audit(
        conn,
        record_id,
        f"HUMAN_{body.decision}",
        {"decision": body.decision, "fields": fields},
    )
    conn.commit()
    return {
        "id": record_id,
        "status": body.decision,
        "verification_token": token,
        "audit_hash": audit_hash,
        "verified_at": now_iso,
    }


@router.get("/gis/{survey_number:path}")
def get_gis_parcel(survey_number: str) -> dict[str, Any]:
    parcel = lookup_gis_parcel(survey_number)
    if not parcel:
        raise HTTPException(status_code=404, detail=f"No cadastral parcel found for {survey_number}")
    return parcel


@router.get("/verify/{record_id}")
def verify_qr_token(
    record_id: str,
    token: str = Query(..., min_length=1),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM land_records WHERE id = ?", (record_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Land record not found")
    token_ok = row["status"] == "VERIFIED" and verify_record_token(record_id, token)

    audit_rows = conn.execute("SELECT * FROM land_audit_logs ORDER BY id ASC").fetchall()
    prev = GENESIS_LAND_HASH
    chain_ok = True
    for a in audit_rows:
        expected = compute_audit_hash(prev, a["record_id"], a["action"], a["payload_json"], a["created_at"])
        if a["prev_hash"] != prev or a["entry_hash"] != expected:
            chain_ok = False
            break
        prev = a["entry_hash"]

    return {
        "record_id": record_id,
        "status": row["status"],
        "token_valid": token_ok,
        "audit_chain_valid": chain_ok,
        "fields": json.loads(row["fields_json"]),
    }


@router.get("/stats")
def bhoomi_stats(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    rows = conn.execute("SELECT status, ocr_confidence, fields_json FROM land_records").fetchall()
    total = len(rows)
    verified = sum(1 for r in rows if r["status"] == "VERIFIED")
    pending = sum(1 for r in rows if r["status"] == "PENDING_REVIEW")
    rejected = sum(1 for r in rows if r["status"] == "REJECTED")
    confs = [float(r["ocr_confidence"]) for r in rows if float(r["ocr_confidence"] or 0) > 0]
    avg_acc = round(sum(confs) / len(confs), 3) if confs else 0.0
    by_district: dict[str, int] = {}
    for r in rows:
        dist = (json.loads(r["fields_json"]) or {}).get("district")
        if dist:
            by_district[str(dist)] = by_district.get(str(dist), 0) + 1
    return {
        "total_processed": total,
        "verified_count": verified,
        "pending_review_count": pending,
        "rejected_count": rejected,
        "avg_extraction_accuracy": avg_acc,
        "by_district": by_district,
    }


@router.get("/audit-trail")
def bhoomi_audit_trail(
    limit: int = Query(default=20, ge=1, le=100),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT id, record_id, action, payload_json, entry_hash, created_at FROM land_audit_logs ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return {
        "total": len(rows),
        "audit_logs": [dict(r) for r in rows],
    }


class OnboardWaterBody(BaseModel):
    crop_key: str = "ragi"
    soil_key: str = "red_loam"
    stage: str = "development"
    conveyance_type: Literal["channel", "pipe"] = "channel"
    area_acre: float | None = None
    geometry: dict[str, Any] | None = None


@router.post("/records/{record_id}/onboard")
def onboard_record_to_water(
    record_id: str,
    body: OnboardWaterBody,
    background_tasks: BackgroundTasks,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Onboard a verified & mapped land record into NeerNeeti water allocation."""
    row = conn.execute("SELECT * FROM land_records WHERE id = ?", (record_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Land record not found")
    if row["plot_id"]:
        return {"status": "already_onboarded", "plot_id": row["plot_id"], "farmer_id": row["farmer_id"]}
    if body.crop_key not in CROPS:
        raise HTTPException(status_code=422, detail=f"Unknown crop_key: {body.crop_key}")
    if body.soil_key not in SOILS:
        raise HTTPException(status_code=422, detail=f"Unknown soil_key: {body.soil_key}")
    if body.stage not in STAGES:
        raise HTTPException(status_code=422, detail=f"Unknown stage: {body.stage}")

    fields = json.loads(row["fields_json"])
    gis = json.loads(row["gis_json"]) if row["gis_json"] else None
    farmer_name = (fields.get("owner_name") or f"Landholder {record_id}").strip()[:60]
    parsed_raw = parse_area_to_acres(fields.get("plot_area") or "") if fields.get("plot_area") else None
    parsed_area = parsed_raw[0] if isinstance(parsed_raw, tuple) else parsed_raw
    acres = float(body.area_acre or parsed_area or (gis.get("area_gis") if gis else None) or 1.0)
    acres = max(0.1, min(20.0, round(acres, 3)))

    geom_to_use = body.geometry or (gis.get("geometry") if gis else None)
    geom_json: str | None = None
    c_lat: float | None = None
    c_lng: float | None = None
    dist_m: float | None = None
    geom_source = "unmapped"
    dist_source = "estimated"

    if geom_to_use and isinstance(geom_to_use, dict) and geom_to_use.get("coordinates"):
        ring = geom_to_use["coordinates"][0]
        ok, err, closed_ring = validate_polygon(ring)
        if ok:
            c_lng, c_lat = centroid_lnglat(closed_ring)
            s_row = conn.execute("SELECT borewell_lat, borewell_lng FROM settings WHERE id = 1").fetchone()
            dist_m = round(haversine_m(float(s_row["borewell_lat"]), float(s_row["borewell_lng"]), c_lat, c_lng), 1)
            geom_json = json.dumps({"type": "Polygon", "coordinates": [closed_ring]})
            geom_source = "user"
            dist_source = "geometry"

    existing_ids = {r["id"] for r in conn.execute("SELECT id FROM plots").fetchall()}
    new_id = next((ch for ch in "GHIJKLMNOPQRSTUVWXYZ" if ch not in existing_ids), f"P{len(existing_ids) + 1}")
    farmer_id = f"F-{new_id}"
    dr_mm = 0.5 * compute_raw_mm(body.crop_key, body.soil_key)
    now_iso = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """
        INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at)
        VALUES (?, ?, '', ?, 'farmer', 'active', ?, ?)
        """,
        (farmer_id, farmer_name, hash_pin("1234"), f"Onboarded from Bhoomi {record_id}", now_iso),
    )
    conn.execute(
        """
        INSERT INTO plots (
            id, farmer, crop_key, area_acre, soil_key, stage,
            dr_mm, days_since_last_irrigation, input_source, reading_age_hours, updated_at,
            geometry, centroid_lat, centroid_lng, distance_m, conveyance_type, geometry_source,
            farmer_id, status, distance_source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 3.0, 'hand_feel', 0.0, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
        """,
        (
            new_id,
            farmer_name,
            body.crop_key,
            acres,
            body.soil_key,
            body.stage,
            dr_mm,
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
    conn.execute(
        "UPDATE land_records SET farmer_id = ?, plot_id = ? WHERE id = ?",
        (farmer_id, new_id, record_id),
    )
    audit_hash = _append_audit(
        conn,
        record_id,
        "ONBOARDED_TO_WATER",
        {"plot_id": new_id, "farmer_id": farmer_id, "area_acre": acres},
    )
    conn.commit()
    version = next_event_version(conn)
    background_tasks.add_task(
        ws_manager.broadcast,
        build_event("farmer.created", f"plot:{new_id}", version, {"plot_id": new_id, "farmer_id": farmer_id, "farmer": farmer_name}),
    )
    return {
        "status": "onboarded",
        "record_id": record_id,
        "plot_id": new_id,
        "farmer_id": farmer_id,
        "farmer": farmer_name,
        "area_acre": acres,
        "audit_hash": audit_hash,
    }
