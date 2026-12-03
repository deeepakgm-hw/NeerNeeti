"""Soil photo API endpoints and storage management."""

import os
from pathlib import Path
import json
import shutil
from datetime import datetime, timezone
from typing import Any, Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
import sqlite3

from app.db import get_connection, init_db
from app.engine.soil_photo import extract_features, quality_check, wetness_from_features
from app.engine.crops import compute_raw_mm
from app.seed import seed_if_empty

def get_db():
    conn = get_connection()
    init_db(conn)
    seed_if_empty(conn)
    try:
        yield conn
    finally:
        conn.close()

router = APIRouter(prefix="/api/soil-photo", tags=["soil-photo"])

PHOTOS_DIR = Path(__file__).resolve().parent.parent / "data" / "photos"
PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

def _load_model():
    model_path = MODELS_DIR / "soil_photo_model.joblib"
    metrics_path = MODELS_DIR / "soil_photo_metrics.json"
    if model_path.exists() and metrics_path.exists():
        import joblib
        model_data = joblib.load(model_path)
        with open(metrics_path, "r") as f:
            metrics = json.load(f)
        if metrics.get("mode") == "trained":
            return model_data, metrics
    return None, None


def _save_stripped_image(file_bytes: bytes) -> str:
    """Save image after stripping EXIF and re-encoding."""
    from PIL import Image
    import io
    img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
    filename = f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S_%f')}.jpg"
    filepath = PHOTOS_DIR / filename
    img.save(filepath, "JPEG", quality=85)
    return str(filepath)


@router.post("/calibrate")
async def calibrate_plot(
    plot_id: str = Form(...),
    kind: Literal["dry", "wet"] = Form(...),
    image: UploadFile = File(...),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    plot = conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    file_bytes = await image.read()
    if len(file_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 8MB)")

    q = quality_check(file_bytes)
    if not q["ok"]:
        raise HTTPException(status_code=400, detail={"message": "Quality check failed", "errors": q["messages_en"]})

    features = extract_features(file_bytes)
    now_iso = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """
        INSERT INTO photo_calibration (plot_id, kind, features_json, created_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(plot_id, kind) DO UPDATE SET
            features_json = excluded.features_json,
            created_at = excluded.created_at
        """,
        (plot_id, kind, json.dumps(features), now_iso),
    )
    conn.commit()

    # Check if both anchors exist now
    anchors = conn.execute(
        "SELECT kind FROM photo_calibration WHERE plot_id = ?", (plot_id,)
    ).fetchall()
    anchor_kinds = [r["kind"] for r in anchors]

    return {
        "status": "ok",
        "plot_id": plot_id,
        "kind": kind,
        "calibrated": "dry" in anchor_kinds and "wet" in anchor_kinds,
        "anchors": anchor_kinds,
    }


@router.post("/analyze")
async def analyze_photo(
    plot_id: str = Form(...),
    image: UploadFile = File(...),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    plot = conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    file_bytes = await image.read()
    if len(file_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 8MB)")

    q = quality_check(file_bytes)
    if not q["ok"]:
        return {
            "quality": q,
            "calibrated": False,
            "wetness": None,
            "class": None,
            "confidence": "Low",
            "message": "Image quality gates failed.",
        }

    features = extract_features(file_bytes)

    # Fetch calibration anchors
    anchors = conn.execute(
        "SELECT kind, features_json FROM photo_calibration WHERE plot_id = ?", (plot_id,)
    ).fetchall()
    anchor_map = {r["kind"]: json.loads(r["features_json"]) for r in anchors}

    if "dry" not in anchor_map or "wet" not in anchor_map:
        return {
            "quality": q,
            "features_summary": features,
            "calibrated": False,
            "wetness": None,
            "class": None,
            "confidence": "Low",
            "message": "Plot not fully calibrated. Please take dry and wet calibration photos first.",
        }

    res = wetness_from_features(features, anchor_map["dry"], anchor_map["wet"])
    if not res["calibrated"]:
        return {
            "quality": q,
            "features_summary": features,
            "calibrated": False,
            "wetness": None,
            "class": None,
            "confidence": "Low",
            "message": res["message_en"],
        }

    w = res["wetness"]
    # Classes: w < 0.33 Dry, 0.33 to 0.66 Moist, above 0.66 Wet
    if w < 0.33:
        suggested_class = "crumbles"
    elif w <= 0.66:
        suggested_class = "loose_ball"
    else:
        suggested_class = "sticky"

    # Confidence: Medium if not near boundaries (0.05)
    near_boundary = (0.28 <= w <= 0.38) or (0.61 <= w <= 0.71)
    confidence = "Low" if near_boundary else "Medium"

    raw = compute_raw_mm(plot["crop_key"], plot["soil_key"])
    # Depletion Dr = RAW x (1 - 0.9 w)
    dr_mm = float(raw * (1.0 - 0.9 * w))

    # Save photo record
    path_saved = _save_stripped_image(file_bytes)
    now_iso = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        """
        INSERT INTO soil_photos (plot_id, path, features_json, predicted_class, wetness, confidence, confirmed_class, accepted, source, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (plot_id, path_saved, json.dumps(features), suggested_class, w, confidence, None, False, "photo", now_iso),
    )
    conn.commit()
    photo_id = cur.lastrowid

    return {
        "photo_id": photo_id,
        "quality": q,
        "features_summary": features,
        "calibrated": True,
        "wetness": round(w, 3),
        "class": suggested_class,
        "confidence": confidence,
        "dr_mm_preview": round(dr_mm, 2),
    }


@router.post("/confirm")
def confirm_soil_photo(
    photo_id: int = Form(...),
    confirmed_class: Literal["crumbles", "loose_ball", "sticky"] = Form(...),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    photo = conn.execute("SELECT * FROM soil_photos WHERE id = ?", (photo_id,)).fetchone()
    if not photo:
        raise HTTPException(status_code=404, detail="Photo record not found")

    plot_id = photo["plot_id"]
    plot = conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone()
    if not plot:
        raise HTTPException(status_code=404, detail="Plot not found")

    from app.engine.soil_input import soil_input_to_depletion
    try:
        dr_mm, input_source, confidence = soil_input_to_depletion(
            crop_key=plot["crop_key"],
            soil_key=plot["soil_key"],
            choice=confirmed_class,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    now_iso = datetime.now(timezone.utc).isoformat()
    accepted = (confirmed_class == photo["predicted_class"])

    conn.execute(
        """
        UPDATE soil_photos
        SET confirmed_class = ?, accepted = ?
        WHERE id = ?
        """,
        (confirmed_class, accepted, photo_id),
    )
    conn.execute(
        """
        UPDATE plots
        SET dr_mm = ?, input_source = 'photo', reading_age_hours = 0.0, updated_at = ?
        WHERE id = ?
        """,
        (dr_mm, now_iso, plot_id),
    )
    conn.execute(
        """
        INSERT INTO soil_updates (plot_id, choice, probe_pct, dr_mm, confidence, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (plot_id, f"photo_{confirmed_class}", None, dr_mm, photo["confidence"], now_iso),
    )
    conn.commit()

    return {
        "status": "ok",
        "plot_id": plot_id,
        "confirmed_class": confirmed_class,
        "accepted": accepted,
        "dr_mm": round(dr_mm, 2),
    }


@router.get("/plots/{plot_id}/status")
def get_plot_photo_status(
    plot_id: str,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    anchors = conn.execute(
        "SELECT kind, created_at FROM photo_calibration WHERE plot_id = ?", (plot_id,)
    ).fetchall()
    anchor_map = {r["kind"]: r["created_at"] for r in anchors}
    return {
        "plot_id": plot_id,
        "calibrated": "dry" in anchor_map and "wet" in anchor_map,
        "anchors": anchor_map,
    }


@router.get("/model-info")
def get_model_info() -> dict[str, Any]:
    model_data, metrics = _load_model()
    if model_data is not None:
        return {
            "mode": "trained",
            "dataset": f"{metrics.get('dataset_size', 0)} images, {metrics.get('n_soils', 0)} soils, {metrics.get('n_lighting', 0)} lighting conditions",
            "metrics": metrics.get("leave_one_soil_out", {}).get(metrics.get("best_model", "Ridge"), {}),
            "note": "Photo estimate is a hint. Not validated in the field.",
        }
    return {
        "mode": "calibration-only",
        "dataset": "None (Per-plot color calibration anchor comparison)",
        "metrics": None,
        "note": "Photo estimate is a hint. Not validated in the field.",
    }
