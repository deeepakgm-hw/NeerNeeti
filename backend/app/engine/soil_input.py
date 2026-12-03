"""Touch-the-soil and optional probe moisture conversion to depletion (Dr mm)."""

import numpy as np

from .crops import CROPS, SOILS, compute_raw_mm, compute_taw_mm

HAND_FEEL_FRACTIONS: dict[str, float] = {
    "crumbles": 1.0,
    "loose_ball": 0.5,
    "sticky": 0.1,
}


def soil_input_to_depletion(
    crop_key: str,
    soil_key: str,
    choice: str | None = None,
    probe_moisture_pct: float | None = None,
) -> tuple[float, str, str]:
    """Convert probe % or hand-feel choice into (dr_mm, input_source, confidence).

    Probe reading takes precedence if provided (confidence High).
    Hand-feel choice maps to fraction of RAW (confidence Medium).
    """
    taw = compute_taw_mm(crop_key, soil_key)

    if probe_moisture_pct is not None:
        soil = SOILS[soil_key]
        crop = CROPS[crop_key]
        theta = probe_moisture_pct / 100.0
        dr = float(np.clip(1000.0 * (soil.fc - theta) * crop.root_m, 0.0, taw))
        return dr, "probe", "High"

    if choice not in HAND_FEEL_FRACTIONS:
        raise ValueError(f"Invalid touch-the-soil choice: {choice!r}")

    raw = compute_raw_mm(crop_key, soil_key)
    dr = float(np.clip(HAND_FEEL_FRACTIONS[choice] * raw, 0.0, taw))
    return dr, "hand_feel", "Medium"
