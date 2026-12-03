"""Seed and reset helpers for the sample Davangere village."""

from datetime import datetime, timezone
import json
import sqlite3

from .engine.crops import DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L
from .engine.needscore import DEFAULT_WEIGHTS
from .engine.seed_village import SEED_PLOTS, build_seed_deliveries


def seed_if_empty(conn: sqlite3.Connection) -> None:
    """Populate database with sample village if plots table is empty."""
    count = conn.execute("SELECT COUNT(*) FROM plots").fetchone()[0]
    if count == 0:
        reset_database(conn)


def reset_database(conn: sqlite3.Connection) -> None:
    """Clear all tables and restore the seeded village and 14-day delivery history."""
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.executescript(
        """
        DELETE FROM votes;
        DELETE FROM plans;
        DELETE FROM soil_updates;
        DELETE FROM deliveries;
        DELETE FROM plots;
        DELETE FROM settings;
        DELETE FROM photo_calibration;
        DELETE FROM soil_photos;
        """
    )

    for p in SEED_PLOTS:
        conn.execute(
            """
            INSERT INTO plots (
                id, farmer, crop_key, area_acre, soil_key, stage,
                dr_mm, days_since_last_irrigation, input_source, reading_age_hours, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                p.id,
                p.farmer,
                p.crop_key,
                p.area_acre,
                p.soil_key,
                p.stage,
                p.dr_mm,
                p.days_since_last_irrigation,
                p.input_source,
                p.reading_age_hours,
                now_iso,
            ),
        )

    conn.execute(
        """
        INSERT INTO settings (
            id, weight_m, weight_g, weight_c, weight_r, weight_t,
            nudge_cap, pump_rate_lpm, windows_json, stock_L, quorum
        ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            DEFAULT_WEIGHTS["M"],
            DEFAULT_WEIGHTS["G"],
            DEFAULT_WEIGHTS["C"],
            DEFAULT_WEIGHTS["R"],
            DEFAULT_WEIGHTS["T"],
            0.08,
            DEFAULT_PUMP_RATE_LPM,
            json.dumps([list(w) for w in DEFAULT_POWER_WINDOWS]),
            DEFAULT_STOCK_L,
            4,
        ),
    )

    for rec in build_seed_deliveries():
        conn.execute(
            """
            INSERT INTO deliveries (date, plot_id, requested_L, allocated_L, delivered_L, note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (rec.date, rec.plot_id, rec.requested_L, rec.allocated_L, rec.delivered_L, "sample data"),
        )

    conn.commit()
