"""NeedScore urgency calculation, tiers, and data-confidence flags."""

from dataclasses import dataclass
import numpy as np

from .crops import CROPS, compute_raw_mm
from .waterbalance import compute_etc_mm

DEFAULT_WEIGHTS: dict[str, float] = {
    "M": 0.30,
    "G": 0.25,
    "C": 0.20,
    "R": 0.15,
    "T": 0.10,
}

CRITICAL_THRESHOLD: float = 0.80


@dataclass(frozen=True)
class NeedBreakdown:
    m: float
    g: float
    c: float
    r: float
    t: float
    score: float
    tier: str
    confidence: str


def classify_tier(score: float) -> str:
    """Map NeedScore in [0, 1] to urgency tier."""
    if score >= 0.80:
        return "Critical"
    if score >= 0.60:
        return "High"
    if score >= 0.40:
        return "Medium"
    return "Low"


def classify_confidence(input_source: str | None, reading_age_hours: float | None) -> str:
    """Classify data confidence from moisture reading source and age."""
    if reading_age_hours is None or reading_age_hours >= 24.0:
        return "Low"
    if input_source == "probe":
        return "High"
    if input_source == "hand_feel":
        return "Medium"
    return "Low"


def compute_needscore(
    dr_mm: float,
    crop_key: str,
    soil_key: str,
    stage: str,
    et0_mm: float,
    rain_forecast_next_48h_mm: float,
    days_since_last_irrigation: float,
    weights: dict[str, float] | None = None,
    input_source: str | None = None,
    reading_age_hours: float | None = None,
) -> NeedBreakdown:
    """Compute NeedScore and factor breakdown for a plot."""
    w = weights or DEFAULT_WEIGHTS
    raw = compute_raw_mm(crop_key, soil_key)
    etc = compute_etc_mm(crop_key, stage, et0_mm)

    m = float(np.clip(dr_mm / raw if raw > 0 else 1.0, 0.0, 1.0))
    g = float(np.clip(CROPS[crop_key].sensitivity[stage], 0.0, 1.0))
    c = float(np.clip(etc / 6.0, 0.0, 1.0))
    r = float(1.0 - np.clip(rain_forecast_next_48h_mm / 15.0, 0.0, 1.0))
    t = float(np.clip(days_since_last_irrigation / 7.0, 0.0, 1.0))

    raw_score = (
        w["M"] * m
        + w["G"] * g
        + w["C"] * c
        + w["R"] * r
        + w["T"] * t
    )
    score = float(np.clip(raw_score, 0.0, 1.0))
    return NeedBreakdown(
        m=m,
        g=g,
        c=c,
        r=r,
        t=t,
        score=score,
        tier=classify_tier(score),
        confidence=classify_confidence(input_source, reading_age_hours),
    )
