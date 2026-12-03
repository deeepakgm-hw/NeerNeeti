"""Single-bucket simplified FAO-56 soil-water balance."""

import numpy as np

from .crops import (
    APPLICATION_EFFICIENCY,
    CROPS,
    SQ_M_PER_ACRE,
    compute_raw_mm,
    compute_taw_mm,
)


def compute_etc_mm(crop_key: str, stage: str, et0_mm: float) -> float:
    """Crop evapotranspiration ETc = ET0 * kc[stage]."""
    return et0_mm * CROPS[crop_key].kc[stage]


def compute_effective_rain_mm(rain_mm: float) -> float:
    """Effective rain = 0 if rain <= 5 mm, else 0.8 * (rain - 5)."""
    if rain_mm <= 5.0:
        return 0.0
    return 0.8 * (rain_mm - 5.0)


def step_depletion_mm(
    dr_mm: float,
    crop_key: str,
    stage: str,
    et0_mm: float,
    rain_mm: float,
    irrigation_net_mm: float = 0.0,
    soil_key: str = "red_loam",
) -> float:
    """Advance daily depletion Dr (mm below field capacity), clipped to [0, TAW]."""
    taw = compute_taw_mm(crop_key, soil_key)
    etc = compute_etc_mm(crop_key, stage, et0_mm)
    loss = etc + CROPS[crop_key].percolation_mm
    eff_rain = compute_effective_rain_mm(rain_mm)
    new_dr = dr_mm + loss - eff_rain - irrigation_net_mm
    return float(np.clip(new_dr, 0.0, taw))


def is_stressed(dr_mm: float, crop_key: str, soil_key: str) -> bool:
    """Stress begins when Dr > RAW."""
    return dr_mm > compute_raw_mm(crop_key, soil_key)


def plot_demand_litres(dr_mm: float, area_acre: float) -> float:
    """Gross water demand (litres) = Dr * area_acre * 4046.86 / 0.80."""
    if dr_mm <= 0.0 or area_acre <= 0.0:
        return 0.0
    return float(dr_mm * area_acre * SQ_M_PER_ACRE / APPLICATION_EFFICIENCY)


def litres_to_net_mm(gross_litres: float, area_acre: float) -> float:
    """Convert gross irrigation litres to net mm depth over the plot."""
    if gross_litres <= 0.0 or area_acre <= 0.0:
        return 0.0
    return float(gross_litres * APPLICATION_EFFICIENCY / (area_acre * SQ_M_PER_ACRE))
