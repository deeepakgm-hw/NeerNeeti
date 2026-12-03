"""Seed and reset helpers for the sample Davangere village."""

from datetime import datetime, timezone
import json
import sqlite3
import threading

_SEED_LOCK = threading.Lock()

from .auth import hash_pin
from .engine.crops import DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L
from .engine.geo import centroid_lnglat, haversine_m, offsets_to_ring
from .engine.needscore import DEFAULT_WEIGHTS
from .engine.passbook import GENESIS_HASH, compute_delivery_hash
from .engine.seed_village import (
    DAVANGERE_LAT,
    DAVANGERE_LON,
    SEED_PLOT_OFFSETS_M,
    SEED_PLOTS,
    build_seed_deliveries,
)


def seed_if_empty(conn: sqlite3.Connection) -> None:
    """Populate database with sample village if plots table is empty."""
    with _SEED_LOCK:
        count = conn.execute("SELECT COUNT(*) FROM plots").fetchone()[0]
        if count == 0:
            reset_database(conn)
        else:
            _backfill_seed_geometries(conn)
            _backfill_delivery_hashes(conn)
            _backfill_farmers(conn)


def _backfill_farmers(conn: sqlite3.Connection) -> None:
    """Idempotently ensure coordinator and farmer rows exist for legacy plots."""
    now_iso = datetime.now(timezone.utc).isoformat()
    coord = conn.execute("SELECT id FROM farmers WHERE id = 'COORD-1'").fetchone()
    if not coord:
        conn.execute(
            """
            INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at)
            VALUES (?, ?, ?, ?, 'coordinator', 'active', 'Demo Water Coordinator', ?)
            """,
            ("COORD-1", "Water Coordinator", "", hash_pin("0000"), now_iso),
        )
    rows = conn.execute("SELECT id, farmer, farmer_id, status FROM plots ORDER BY id").fetchall()
    for r in rows:
        if not r["farmer_id"]:
            fid = f"F-{r['id']}"
            existing_f = conn.execute("SELECT id FROM farmers WHERE id = ?", (fid,)).fetchone()
            if not existing_f:
                conn.execute(
                    """
                    INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at)
                    VALUES (?, ?, '', ?, 'farmer', ?, '', ?)
                    """,
                    (fid, r["farmer"], hash_pin("1234"), r["status"] or "active", now_iso),
                )
            conn.execute("UPDATE plots SET farmer_id = ? WHERE id = ?", (fid, r["id"]))
    conn.execute(
        "INSERT OR IGNORE INTO app_meta (key, value) VALUES ('event_version', '0')"
    )
    conn.commit()


def _backfill_delivery_hashes(conn: sqlite3.Connection) -> None:
    """Ensure legacy delivery rows have a valid SHA-256 hash chain."""
    missing = conn.execute(
        "SELECT COUNT(*) FROM deliveries WHERE entry_hash IS NULL"
    ).fetchone()[0]
    if missing == 0:
        return
    rows = conn.execute("SELECT * FROM deliveries ORDER BY id ASC").fetchall()
    prev = GENESIS_HASH
    for r in rows:
        h = compute_delivery_hash(
            prev_hash=prev,
            date=str(r["date"]),
            plot_id=str(r["plot_id"]),
            requested_L=float(r["requested_L"]),
            allocated_L=float(r["allocated_L"]),
            delivered_L=float(r["delivered_L"]),
            note=str(r["note"] or ""),
        )
        conn.execute(
            "UPDATE deliveries SET prev_hash = ?, entry_hash = ? WHERE id = ?",
            (prev, h, r["id"]),
        )
        prev = h
    conn.commit()


def _backfill_seed_geometries(conn: sqlite3.Connection) -> None:
    """Ensure existing seeded plots have geometry/centroid/distance after migration."""
    row = conn.execute("SELECT borewell_lat, borewell_lng FROM settings WHERE id = 1").fetchone()
    b_lat = row["borewell_lat"] if row and row["borewell_lat"] is not None else DAVANGERE_LAT
    b_lng = row["borewell_lng"] if row and row["borewell_lng"] is not None else DAVANGERE_LON

    missing = conn.execute(
        "SELECT id FROM plots WHERE geometry IS NULL AND geometry_source = 'seed'"
    ).fetchall()
    for r in missing:
        pid = r["id"]
        if pid in SEED_PLOT_OFFSETS_M:
            e1, e2, n1, n2 = SEED_PLOT_OFFSETS_M[pid]
            ring = offsets_to_ring(b_lat, b_lng, e1, e2, n1, n2)
            c_lng, c_lat = centroid_lnglat(ring)
            dist_m = round(haversine_m(b_lat, b_lng, c_lat, c_lng), 1)
            geojson = json.dumps({"type": "Polygon", "coordinates": [ring]})
            conn.execute(
                """
                UPDATE plots
                SET geometry = ?, centroid_lat = ?, centroid_lng = ?, distance_m = ?,
                    conveyance_type = 'channel', geometry_source = 'seed'
                WHERE id = ?
                """,
                (geojson, c_lat, c_lng, dist_m, pid),
            )
    if missing:
        conn.commit()


def reset_database(conn: sqlite3.Connection) -> None:
    """Clear all tables and restore the seeded village and 14-day delivery history."""
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.executescript(
        """
        DELETE FROM sessions;
        DELETE FROM votes;
        DELETE FROM plans;
        DELETE FROM soil_updates;
        DELETE FROM deliveries;
        DELETE FROM plots;
        DELETE FROM farmers;
        DELETE FROM settings;
        DELETE FROM photo_calibration;
        DELETE FROM soil_photos;
        """
    )
    conn.execute(
        "INSERT OR IGNORE INTO app_meta (key, value) VALUES ('event_version', '0')"
    )

    conn.execute(
        """
        INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at)
        VALUES (?, ?, ?, ?, 'coordinator', 'active', 'Demo Water Coordinator', ?)
        """,
        ("COORD-1", "Water Coordinator", "", hash_pin("0000"), now_iso),
    )

    for p in SEED_PLOTS:
        farmer_id = f"F-{p.id}"
        conn.execute(
            """
            INSERT INTO farmers (id, name, phone, pin_hash, role, status, notes, created_at)
            VALUES (?, ?, '', ?, 'farmer', 'active', '', ?)
            """,
            (farmer_id, p.farmer, hash_pin("1234"), now_iso),
        )
        e1, e2, n1, n2 = SEED_PLOT_OFFSETS_M[p.id]
        ring = offsets_to_ring(DAVANGERE_LAT, DAVANGERE_LON, e1, e2, n1, n2)
        c_lng, c_lat = centroid_lnglat(ring)
        dist_m = round(haversine_m(DAVANGERE_LAT, DAVANGERE_LON, c_lat, c_lng), 1)
        geojson = json.dumps({"type": "Polygon", "coordinates": [ring]})
        conn.execute(
            """
            INSERT INTO plots (
                id, farmer, crop_key, area_acre, soil_key, stage,
                dr_mm, days_since_last_irrigation, input_source, reading_age_hours, updated_at,
                geometry, centroid_lat, centroid_lng, distance_m, conveyance_type, geometry_source,
                farmer_id, status, distance_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', 'geometry')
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
                geojson,
                c_lat,
                c_lng,
                dist_m,
                "channel",
                "seed",
                farmer_id,
            ),
        )

    conn.execute(
        """
        INSERT INTO settings (
            id, weight_m, weight_g, weight_c, weight_r, weight_t,
            nudge_cap, pump_rate_lpm, windows_json, stock_L, quorum,
            borewell_lat, borewell_lng, borewell_label, tail_end_shield, lifeline_pct
        ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            DAVANGERE_LAT,
            DAVANGERE_LON,
            "Shared Borewell",
            0,
            0.0,
        ),
    )

    prev_hash = GENESIS_HASH
    for rec in build_seed_deliveries():
        note = "sample data"
        entry_hash = compute_delivery_hash(
            prev_hash=prev_hash,
            date=rec.date,
            plot_id=rec.plot_id,
            requested_L=rec.requested_L,
            allocated_L=rec.allocated_L,
            delivered_L=rec.delivered_L,
            note=note,
        )
        conn.execute(
            """
            INSERT INTO deliveries (date, plot_id, requested_L, allocated_L, delivered_L, note, prev_hash, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec.date,
                rec.plot_id,
                rec.requested_L,
                rec.allocated_L,
                rec.delivered_L,
                note,
                prev_hash,
                entry_hash,
            ),
        )
        prev_hash = entry_hash

    conn.commit()
