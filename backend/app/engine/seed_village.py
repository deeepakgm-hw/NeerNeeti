"""Seed village data structure for Davangere (sample data, not agronomic advice)."""

from dataclasses import dataclass

from .crops import compute_raw_mm
from .ledger import DeliveryRecord

DAVANGERE_LAT: float = 14.4644
DAVANGERE_LON: float = 75.9218

# Illustrative metre offsets (east_min, east_max, north_min, north_max) from borewell
SEED_PLOT_OFFSETS_M: dict[str, tuple[float, float, float, float]] = {
    "A": (45.0, 105.0, 0.0, 67.45),       # 1.0 ac, centroid ~82 m
    "B": (-125.0, -75.0, 35.0, 99.75),    # 0.8 ac, centroid ~121 m
    "C": (125.0, 185.0, 40.0, 107.45),    # 1.0 ac, centroid ~172 m
    "D": (-75.0, -15.0, -240.0, -172.55), # 1.0 ac, centroid ~211 m
    "E": (205.0, 265.0, 135.0, 202.45),   # 1.0 ac, centroid ~289 m
    "F": (-300.0, -230.0, -250.0, -180.63), # 1.2 ac, centroid ~341 m
}


@dataclass(frozen=True)
class SeedPlot:
    id: str
    farmer: str
    crop_key: str
    area_acre: float
    soil_key: str
    stage: str
    raw_fraction: float
    days_since_last_irrigation: float
    input_source: str | None
    reading_age_hours: float | None

    @property
    def dr_mm(self) -> float:
        return self.raw_fraction * compute_raw_mm(self.crop_key, self.soil_key)


SEED_PLOTS: tuple[SeedPlot, ...] = (
    SeedPlot(
        id="A",
        farmer="Ramesh",
        crop_key="paddy",
        area_acre=1.0,
        soil_key="red_loam",
        stage="mid",
        raw_fraction=0.95,
        days_since_last_irrigation=5.0,
        input_source="hand_feel",
        reading_age_hours=4.0,
    ),
    SeedPlot(
        id="B",
        farmer="Lakshmi",
        crop_key="tomato",
        area_acre=0.8,
        soil_key="red_loam",
        stage="mid",
        raw_fraction=0.80,
        days_since_last_irrigation=4.0,
        input_source="probe",
        reading_age_hours=2.0,
    ),
    SeedPlot(
        id="F",
        farmer="Geetha",
        crop_key="areca",
        area_acre=1.2,
        soil_key="black_clay",
        stage="mid",
        raw_fraction=0.60,
        days_since_last_irrigation=4.0,
        input_source="hand_feel",
        reading_age_hours=8.0,
    ),
    SeedPlot(
        id="C",
        farmer="Manjunath",
        crop_key="ragi",
        area_acre=1.0,
        soil_key="red_loam",
        stage="development",
        raw_fraction=0.50,
        days_since_last_irrigation=3.0,
        input_source="hand_feel",
        reading_age_hours=30.0,
    ),
    SeedPlot(
        id="D",
        farmer="Savitha",
        crop_key="groundnut",
        area_acre=1.0,
        soil_key="sandy_loam",
        stage="development",
        raw_fraction=0.35,
        days_since_last_irrigation=3.0,
        input_source="hand_feel",
        reading_age_hours=6.0,
    ),
    SeedPlot(
        id="E",
        farmer="Basavaraj",
        crop_key="maize",
        area_acre=1.0,
        soil_key="black_clay",
        stage="development",
        raw_fraction=0.25,
        days_since_last_irrigation=2.0,
        input_source=None,
        reading_age_hours=None,
    ),
)


def build_seed_deliveries() -> list[DeliveryRecord]:
    """Build 14 days of sample delivery history where Savitha (D) received clearly less."""
    # (plot_id, daily_requested_L, daily_delivered_L) -> Savitha ~52%, others ~70-90%
    profiles = [
        ("A", 22000.0, 19800.0),  # 90%
        ("B", 18000.0, 15300.0),  # 85%
        ("F", 18000.0, 14400.0),  # 80%
        ("C", 16000.0, 11200.0),  # 70%
        ("D", 15000.0, 7800.0),   # 52% - clearly short
        ("E", 16000.0, 12000.0),  # 75%
    ]
    records: list[DeliveryRecord] = []
    for day in range(1, 15):
        date_str = f"2026-11-{18 + day:02d}" if 18 + day <= 30 else f"2026-12-{day - 12:02d}"
        for pid, req, deliv in profiles:
            # Slight day-to-day variation while keeping exact 14-day averages
            jitter = ((day % 3) - 1) * 400.0
            records.append(
                DeliveryRecord(
                    date=date_str,
                    plot_id=pid,
                    requested_L=req,
                    allocated_L=deliv + 500.0,
                    delivered_L=max(0.0, deliv + jitter),
                )
            )
    return records
