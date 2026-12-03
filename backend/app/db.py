"""SQLite connection and schema management for NeerNeeti."""

import os
from pathlib import Path
import sqlite3

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "neerneeti.db"


def get_db_path() -> Path:
    env_path = os.environ.get("NEERNEETI_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create all tables if they do not exist."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS plots (
            id TEXT PRIMARY KEY,
            farmer TEXT NOT NULL,
            crop_key TEXT NOT NULL,
            area_acre REAL NOT NULL,
            soil_key TEXT NOT NULL,
            stage TEXT NOT NULL,
            dr_mm REAL NOT NULL,
            days_since_last_irrigation REAL NOT NULL,
            input_source TEXT,
            reading_age_hours REAL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            weight_m REAL NOT NULL,
            weight_g REAL NOT NULL,
            weight_c REAL NOT NULL,
            weight_r REAL NOT NULL,
            weight_t REAL NOT NULL,
            nudge_cap REAL NOT NULL,
            pump_rate_lpm REAL NOT NULL,
            windows_json TEXT NOT NULL,
            stock_L REAL NOT NULL,
            quorum INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            status TEXT NOT NULL,
            json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS deliveries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            plot_id TEXT NOT NULL,
            requested_L REAL NOT NULL,
            allocated_L REAL NOT NULL,
            delivered_L REAL NOT NULL,
            note TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL,
            plot_id TEXT NOT NULL,
            vote TEXT NOT NULL,
            concern TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(plan_id, plot_id)
        );

        CREATE TABLE IF NOT EXISTS soil_updates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plot_id TEXT NOT NULL,
            choice TEXT,
            probe_pct REAL,
            dr_mm REAL NOT NULL,
            confidence TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS farmers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            pin_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'farmer',
            status TEXT NOT NULL DEFAULT 'active',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            deactivated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            farmer_id TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS app_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS photo_calibration (
            plot_id TEXT NOT NULL,
            kind TEXT NOT NULL, -- 'dry' | 'wet'
            features_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (plot_id, kind)
        );

        CREATE TABLE IF NOT EXISTS soil_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plot_id TEXT NOT NULL,
            path TEXT NOT NULL,
            features_json TEXT NOT NULL,
            predicted_class TEXT,
            wetness REAL,
            confidence TEXT NOT NULL,
            confirmed_class TEXT,
            accepted BOOLEAN,
            source TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS land_records (
            id TEXT PRIMARY KEY,
            farmer_id TEXT,
            plot_id TEXT,
            filename TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'en',
            ocr_provider TEXT NOT NULL,
            ocr_confidence REAL NOT NULL DEFAULT 0.0,
            raw_text TEXT NOT NULL DEFAULT '',
            fields_json TEXT NOT NULL,
            validation_json TEXT NOT NULL,
            gis_json TEXT,
            status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
            verification_token TEXT,
            created_at TEXT NOT NULL,
            verified_at TEXT
        );

        CREATE TABLE IF NOT EXISTS land_audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id TEXT NOT NULL,
            action TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            prev_hash TEXT NOT NULL,
            entry_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    _ensure_columns(
        conn,
        "plots",
        {
            "geometry": "TEXT",
            "centroid_lat": "REAL",
            "centroid_lng": "REAL",
            "distance_m": "REAL",
            "conveyance_type": "TEXT NOT NULL DEFAULT 'channel'",
            "geometry_source": "TEXT NOT NULL DEFAULT 'seed'",
            "farmer_id": "TEXT",
            "status": "TEXT NOT NULL DEFAULT 'active'",
            "distance_source": "TEXT NOT NULL DEFAULT 'geometry'",
            "deactivated_at": "TEXT",
        },
    )
    _ensure_columns(
        conn,
        "plans",
        {
            "participant_ids_json": "TEXT",
            "quorum_required": "INTEGER",
        },
    )
    _ensure_columns(
        conn,
        "settings",
        {
            "borewell_lat": "REAL NOT NULL DEFAULT 14.4644",
            "borewell_lng": "REAL NOT NULL DEFAULT 75.9218",
            "borewell_label": "TEXT NOT NULL DEFAULT 'Shared Borewell'",
            "tail_end_shield": "INTEGER NOT NULL DEFAULT 0",
            "lifeline_pct": "REAL NOT NULL DEFAULT 0.0",
        },
    )
    _ensure_columns(
        conn,
        "deliveries",
        {
            "prev_hash": "TEXT",
            "entry_hash": "TEXT",
        },
    )
    conn.commit()


def _ensure_columns(
    conn: sqlite3.Connection,
    table: str,
    columns: dict[str, str],
) -> None:
    """Idempotently add missing columns to an existing SQLite table."""
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for col_name, col_def in columns.items():
        if col_name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")
