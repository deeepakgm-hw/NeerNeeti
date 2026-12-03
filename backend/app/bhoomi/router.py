"""FastAPI router for Bhoomi Land Intelligence (OCR, extraction, GIS, and verification)."""

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any, Literal
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel

from app.db import get_connection, init_db
from app.seed import seed_if_empty

from .engine import (
    compute_audit_hash,
    extract_and_validate_land_record,
    generate_verification_token,
    lookup_gis_parcel,
    run_document_ocr,
    verify_record_token,
)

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
