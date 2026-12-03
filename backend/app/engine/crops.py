"""Illustrative crop, soil, and system constants for NeerNeeti.

Note: Crop and soil parameters are illustrative starting values,
not agronomic advice.
"""

from dataclasses import dataclass

SQ_M_PER_ACRE: float = 4046.86
APPLICATION_EFFICIENCY: float = 0.80
DEFAULT_PUMP_RATE_LPM: float = 300.0  # 18,000 L/h
DEFAULT_POWER_WINDOWS: tuple[tuple[int, int], ...] = ((360, 600), (1080, 1200))
DEFAULT_STOCK_L: float = 108_000.0

STAGES = ("initial", "development", "mid", "late")


@dataclass(frozen=True)
class CropSpec:
    key: str
    name_en: str
    name_kn: str  # needs native review
    kc: dict[str, float]
    p: float  # allowed depletion fraction
    root_m: float
    sensitivity: dict[str, float]
    percolation_mm: float
    is_perennial: bool = False


@dataclass(frozen=True)
class SoilSpec:
    key: str
    name_en: str
    fc: float  # field capacity (m3/m3)
    wp: float  # wilting point (m3/m3)


CROPS: dict[str, CropSpec] = {
    "paddy": CropSpec(
        key="paddy",
        name_en="Paddy",
        name_kn="ಭತ್ತ",
        kc={"initial": 1.05, "development": 1.10, "mid": 1.20, "late": 0.90},
        p=0.20,
        root_m=0.30,
        sensitivity={"initial": 0.50, "development": 0.70, "mid": 1.00, "late": 0.40},
        percolation_mm=4.0,
    ),
    "tomato": CropSpec(
        key="tomato",
        name_en="Tomato",
        name_kn="ಟೊಮೆಟೊ",
        kc={"initial": 0.60, "development": 0.90, "mid": 1.15, "late": 0.80},
        p=0.40,
        root_m=0.70,
        sensitivity={"initial": 0.40, "development": 0.65, "mid": 1.00, "late": 0.60},
        percolation_mm=0.0,
    ),
    "ragi": CropSpec(
        key="ragi",
        name_en="Ragi",
        name_kn="ರಾಗಿ",
        kc={"initial": 0.30, "development": 0.70, "mid": 1.00, "late": 0.30},
        p=0.55,
        root_m=0.80,
        sensitivity={"initial": 0.30, "development": 0.60, "mid": 0.90, "late": 0.30},
        percolation_mm=0.0,
    ),
    "groundnut": CropSpec(
        key="groundnut",
        name_en="Groundnut",
        name_kn="ಶೇಂಗಾ",
        kc={"initial": 0.40, "development": 0.80, "mid": 1.15, "late": 0.60},
        p=0.50,
        root_m=0.50,
        sensitivity={"initial": 0.30, "development": 0.60, "mid": 1.00, "late": 0.40},
        percolation_mm=0.0,
    ),
    "maize": CropSpec(
        key="maize",
        name_en="Maize",
        name_kn="ಮೆಕ್ಕೆಜೋಳ",
        kc={"initial": 0.40, "development": 0.80, "mid": 1.20, "late": 0.60},
        p=0.55,
        root_m=0.90,
        sensitivity={"initial": 0.30, "development": 0.60, "mid": 1.00, "late": 0.35},
        percolation_mm=0.0,
    ),
    "areca": CropSpec(
        key="areca",
        name_en="Areca nut",
        name_kn="ಅಡಿಕೆ",
        kc={"initial": 0.80, "development": 0.90, "mid": 1.00, "late": 1.00},
        p=0.35,
        root_m=0.90,
        sensitivity={"initial": 0.70, "development": 0.70, "mid": 0.80, "late": 0.80},
        percolation_mm=0.0,
        is_perennial=True,
    ),
}

SOILS: dict[str, SoilSpec] = {
    "sandy_loam": SoilSpec(key="sandy_loam", name_en="Sandy loam", fc=0.23, wp=0.10),
    "red_loam": SoilSpec(key="red_loam", name_en="Red loam", fc=0.28, wp=0.14),
    "black_clay": SoilSpec(key="black_clay", name_en="Black clay", fc=0.40, wp=0.22),
}


def compute_taw_mm(crop_key: str, soil_key: str) -> float:
    """Total Available Water (mm) = 1000 * (FC - WP) * root_m."""
    crop = CROPS[crop_key]
    soil = SOILS[soil_key]
    return 1000.0 * (soil.fc - soil.wp) * crop.root_m


def compute_raw_mm(crop_key: str, soil_key: str) -> float:
    """Readily Available Water (mm) = p * TAW."""
    crop = CROPS[crop_key]
    return crop.p * compute_taw_mm(crop_key, soil_key)
