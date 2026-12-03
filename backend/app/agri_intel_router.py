"""Unified Agricultural Intelligence router for Mrida (Soil), Fasal (Crops), Ritu (Climate), and Sahay (Farmer Services)."""

from datetime import datetime, timezone
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .auth import extract_token, get_session_user
from .db import get_connection
from .engine.crops import CROPS, SOILS, STAGES, compute_raw_mm
from .engine.waterbalance import plot_demand_litres
from .weather import get_weather

router = APIRouter(prefix="/api/agri", tags=["agri-intelligence"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_user(token: str | None = Depends(extract_token)) -> dict[str, Any]:
    conn = get_connection()
    try:
        user = get_session_user(conn, token)
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required.")
        return user
    finally:
        conn.close()


class CropPlanCreateRequest(BaseModel):
    parcel_id: str = Field(..., min_length=1)
    crop_key: str = "ragi"
    variety: str = ""
    sowing_date: str = ""
    stage: str = "development"
    cultivated_area_acre: float = Field(..., gt=0.05, le=200.0)
    irrigation_method: str = "channel"
    season: str = "Kharif"


@router.get("/mrida/recommendations")
def get_mrida_recommendations(
    parcel_id: str,
    user: dict[str, Any] = Depends(_require_user),
):
    """Deterministic soil health & improvement guidance derived strictly from persisted soil_profiles & soil_updates."""
    conn = get_connection()
    try:
        plot = conn.execute("SELECT * FROM plots WHERE id = ? AND status = 'active'", (parcel_id,)).fetchone()
        if not plot:
            raise HTTPException(status_code=404, detail="Parcel not found.")

        profile = conn.execute(
            "SELECT * FROM soil_profiles WHERE parcel_id = ? ORDER BY updated_at DESC LIMIT 1",
            (parcel_id,),
        ).fetchone()
        obs = conn.execute(
            "SELECT * FROM soil_updates WHERE plot_id = ? ORDER BY created_at DESC LIMIT 1",
            (parcel_id,),
        ).fetchone()

        recommendations: list[dict[str, str]] = []
        missing_fields: list[str] = []

        if not profile and not obs:
            return {
                "parcel_id": parcel_id,
                "parcel_name": plot["farmer"],
                "status": "insufficient_data",
                "recommendations": [],
                "missing_fields": ["soil_profile", "soil_observation"],
                "disclaimer": "Enter soil observations or laboratory test results to receive soil guidance.",
            }

        if obs:
            if obs["choice"] == "crumbles":
                recommendations.append(
                    {
                        "category": "Soil Moisture",
                        "finding": f"Hand-feel reported as dry/crumbly (estimated depletion {round(obs['dr_mm'], 1)} mm).",
                        "action": "Schedule irrigation soon and consider organic mulching to reduce evaporation.",
                        "source": "farmer_observation",
                    }
                )
            elif obs["choice"] == "sticky":
                recommendations.append(
                    {
                        "category": "Soil Moisture",
                        "finding": "Hand-feel reported as wet/sticky.",
                        "action": "Delay irrigation to avoid waterlogging and root stress.",
                        "source": "farmer_observation",
                    }
                )

        if profile:
            ph = profile["ph"]
            if ph is None:
                missing_fields.append("pH")
            elif ph < 6.0:
                recommendations.append(
                    {
                        "category": "Soil Acidity (pH)",
                        "finding": f"Measured pH is {ph} (acidic).",
                        "action": "Apply agricultural lime based on local extension dosage and incorporate organic compost.",
                        "source": profile["source"],
                    }
                )
            elif ph > 8.0:
                recommendations.append(
                    {
                        "category": "Soil Alkalinity (pH)",
                        "finding": f"Measured pH is {ph} (alkaline).",
                        "action": "Incorporate gypsum or green manure and ensure proper drainage.",
                        "source": profile["source"],
                    }
                )
            else:
                recommendations.append(
                    {
                        "category": "Soil pH",
                        "finding": f"Measured pH is {ph} (neutral/favourable range 6.0–8.0).",
                        "action": "Maintain organic matter through crop residue incorporation.",
                        "source": profile["source"],
                    }
                )

            oc = profile["organic_carbon"]
            if oc is None:
                missing_fields.append("organic_carbon")
            elif oc < 0.5:
                recommendations.append(
                    {
                        "category": "Organic Carbon",
                        "finding": f"Organic carbon is low ({oc}%).",
                        "action": "Add farmyard manure (FYM), vermicompost, or green leaf manure before sowing.",
                        "source": profile["source"],
                    }
                )

            for nutrient, key, low_thresh, unit in [
                ("Nitrogen", "nitrogen", 280.0, "kg/ha"),
                ("Phosphorus", "phosphorus", 11.0, "kg/ha"),
                ("Potassium", "potassium", 120.0, "kg/ha"),
            ]:
                val = profile[key]
                if val is None:
                    missing_fields.append(key)
                elif val < low_thresh:
                    recommendations.append(
                        {
                            "category": f"{nutrient} Fertility",
                            "finding": f"Recorded {nutrient} is {val} {unit} (below {low_thresh} {unit} threshold).",
                            "action": f"Supplement {nutrient} using split application or bio-fertilizers per local Krishi Vigyan Kendra guidance.",
                            "source": profile["source"],
                        }
                    )
        else:
            missing_fields.extend(["pH", "EC", "organic_carbon", "NPK"])

        return {
            "parcel_id": parcel_id,
            "parcel_name": plot["farmer"],
            "status": "ready",
            "recommendations": recommendations,
            "missing_fields": missing_fields,
            "disclaimer": "Recommendations are rule-based guidance from your entered soil records. Confirm dosages with local agricultural officers.",
        }
    finally:
        conn.close()


@router.get("/fasal/recommendations")
def get_fasal_recommendations(
    parcel_id: str | None = None,
    season: str = "Kharif",
    user: dict[str, Any] = Depends(_require_user),
):
    """Transparent crop suitability & water-demand analysis using parcel soil, area, and Ritu weather."""
    conn = get_connection()
    try:
        plot = None
        if parcel_id:
            plot = conn.execute("SELECT * FROM plots WHERE id = ? AND status = 'active'", (parcel_id,)).fetchone()
        if not plot:
            plot = conn.execute(
                "SELECT * FROM plots WHERE farmer_id = ? AND status = 'active' ORDER BY updated_at DESC LIMIT 1",
                (user["farmer_id"],),
            ).fetchone()

        area_acre = float(plot["area_acre"]) if plot else 1.0
        soil_key = plot["soil_key"] if plot and plot["soil_key"] in SOILS else "red_loam"
        weather = get_weather()
        rain_48h = float(weather.get("rain_next_48h_mm", 0.0))
        et0 = float(weather.get("et0_today_mm", 4.5))

        recs = []
        for ckey, crop in CROPS.items():
            raw_mm = compute_raw_mm(ckey, soil_key)
            est_demand_L = round(plot_demand_litres(raw_mm * 0.5, area_acre), 1)
            suitability = "High" if (not crop.is_perennial and et0 <= 6.0) else "Moderate"
            if ckey == "paddy" and rain_48h < 2.0 and soil_key == "sandy_loam":
                suitability = "Water-Intensive"

            reasons = [
                f"Soil ({SOILS[soil_key].name_en}) readily available water capacity is {round(raw_mm, 1)} mm.",
                f"Estimated irrigation cycle demand for {area_acre} ac: {int(est_demand_L):,} L.",
                f"Climate context: ET₀ {et0} mm/day, 48h rain forecast {rain_48h} mm ({weather.get('source', 'sample')}).",
            ]
            risk = (
                "High water requirement; verify shared borewell capacity before sowing."
                if ckey == "paddy"
                else ("Perennial crop requires dry-season lifeline water." if crop.is_perennial else "Sensitive during flowering/mid-stage moisture deficit.")
            )
            recs.append(
                {
                    "crop_key": ckey,
                    "crop_en": crop.name_en,
                    "crop_kn": crop.name_kn,
                    "is_perennial": crop.is_perennial,
                    "suitability": suitability,
                    "estimated_cycle_demand_L": est_demand_L,
                    "season": season,
                    "reasons": reasons,
                    "risk": risk,
                }
            )

        return {
            "parcel_id": plot["id"] if plot else None,
            "parcel_name": plot["farmer"] if plot else "Default 1.0 ac estimate (no parcel selected)",
            "area_acre": area_acre,
            "soil_key": soil_key,
            "weather_source": weather.get("source", "sample"),
            "recommendations": recs,
            "disclaimer": "Crop suitability and water estimates are planning guidance based on documented crop/soil tables, not yield guarantees.",
        }
    finally:
        conn.close()


@router.get("/crops")
def list_user_crops(user: dict[str, Any] = Depends(_require_user)):
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT cr.*, p.farmer AS parcel_name
            FROM crop_records cr
            JOIN plots p ON p.id = cr.parcel_id
            WHERE cr.farmer_id = ?
            ORDER BY cr.updated_at DESC
            """,
            (user["farmer_id"],),
        ).fetchall()
        return {
            "crops": [
                {
                    **dict(r),
                    "crop_en": CROPS[r["crop_key"]].name_en if r["crop_key"] in CROPS else r["crop_key"],
                }
                for r in rows
            ]
        }
    finally:
        conn.close()


@router.post("/crops", status_code=201)
def create_user_crop(req: CropPlanCreateRequest, user: dict[str, Any] = Depends(_require_user)):
    if req.crop_key not in CROPS:
        raise HTTPException(status_code=400, detail="Unsupported crop_key")
    if req.stage not in STAGES:
        raise HTTPException(status_code=400, detail="Unsupported growth stage")
    conn = get_connection()
    try:
        owned = conn.execute(
            "SELECT id FROM plots WHERE id = ? AND farmer_id = ? AND status = 'active'",
            (req.parcel_id, user["farmer_id"]),
        ).fetchone()
        if not owned:
            raise HTTPException(status_code=403, detail="You can only add crops to your own land parcel.")
        cid = f"crp_{uuid.uuid4().hex[:10]}"
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO crop_records (id, parcel_id, farmer_id, crop_key, variety, sowing_date, stage, cultivated_area_acre, irrigation_method, season, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (cid, req.parcel_id, user["farmer_id"], req.crop_key, req.variety.strip(), req.sowing_date.strip(), req.stage, req.cultivated_area_acre, req.irrigation_method.strip(), req.season.strip(), now, now),
        )
        conn.execute(
            "UPDATE plots SET crop_key = ?, stage = ?, updated_at = ? WHERE id = ?",
            (req.crop_key, req.stage, now, req.parcel_id),
        )
        conn.commit()
        return {"id": cid, "parcel_id": req.parcel_id, "crop_key": req.crop_key, "stage": req.stage}
    finally:
        conn.close()


@router.get("/ritu/weather")
def get_ritu_weather():
    """Return Ritu climate intelligence with explicit source provenance & irrigation advisory."""
    w = get_weather()
    et0 = float(w.get("et0_today_mm", 4.5))
    rain = float(w.get("rain_next_48h_mm", 0.0))
    source = w.get("source", "sample")

    if rain >= 10.0:
        advisory = "Significant rainfall forecast in next 48h — consider deferring non-critical irrigation turns."
        alert_level = "Rain Watch"
    elif et0 >= 6.0:
        advisory = "High evaporative demand (ET₀ >= 6 mm/day) — prioritize sensitive mid-stage crops and early-morning/evening turns."
        alert_level = "Heat / High ET₀"
    else:
        advisory = "Moderate evaporative demand — follow standard group Water Clock schedule."
        alert_level = "Normal"

    return {
        "source": source,
        "fetched_at": w.get("fetched_at") or _now_iso(),
        "et0_today_mm": et0,
        "rain_next_48h_mm": rain,
        "alert_level": alert_level,
        "irrigation_advisory": advisory,
        "is_live": source == "live",
        "disclaimer": "Weather forecasts carry uncertainty and may change with local micro-climate conditions.",
    }


@router.get("/sahay/overview")
def get_sahay_overview(user: dict[str, Any] = Depends(_require_user)):
    """Return real notifications, factual farm report counts, and verified official scheme reference links."""
    conn = get_connection()
    try:
        notifications = conn.execute(
            """
            SELECT ge.*, g.name AS group_name
            FROM group_events ge
            JOIN borewell_memberships bm ON bm.group_id = ge.group_id AND bm.farmer_id = ? AND bm.status = 'active'
            JOIN borewell_groups g ON g.id = ge.group_id
            ORDER BY ge.created_at DESC
            LIMIT 25
            """,
            (user["farmer_id"],),
        ).fetchall()
        parcel_count = conn.execute(
            "SELECT COUNT(*) AS c FROM plots WHERE farmer_id = ? AND status = 'active'",
            (user["farmer_id"],),
        ).fetchone()["c"]
        crop_count = conn.execute(
            "SELECT COUNT(*) AS c FROM crop_records WHERE farmer_id = ?",
            (user["farmer_id"],),
        ).fetchone()["c"]

        schemes = [
            {
                "name": "PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)",
                "category": "Income Support",
                "summary": "Direct income support for eligible landholding farmer families.",
                "official_url": "https://pmkisan.gov.in/",
            },
            {
                "name": "Soil Health Card Scheme",
                "category": "Soil Testing",
                "summary": "Crop-wise nutrient recommendations based on soil test results.",
                "official_url": "https://soilhealth.dac.gov.in/",
            },
            {
                "name": "PMFBY (Pradhan Mantri Fasal Bima Yojana)",
                "category": "Crop Insurance",
                "summary": "Crop insurance coverage against natural calamities and yield loss.",
                "official_url": "https://pmfby.gov.in/",
            },
            {
                "name": "Kisan Call Centre (Toll-Free 1800-180-1551)",
                "category": "Farmer Helpline",
                "summary": "Multilingual agricultural advisory helpline from Ministry of Agriculture.",
                "official_url": "https://mkisan.gov.in/",
            },
        ]

        return {
            "farmer_id": user["farmer_id"],
            "farmer_name": user["name"],
            "parcel_count": parcel_count,
            "crop_count": crop_count,
            "notifications": [dict(n) for n in notifications],
            "schemes": schemes,
            "scheme_disclaimer": "Scheme information is provided for guidance. Official eligibility and approval must be confirmed through the relevant government portal or officer.",
        }
    finally:
        conn.close()
