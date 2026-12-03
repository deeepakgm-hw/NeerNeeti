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
        """
    )
    conn.commit()
