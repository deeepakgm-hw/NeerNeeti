"""Native FastAPI WebSocket connection manager and event envelope helpers."""

import asyncio
from datetime import datetime, timezone
import sqlite3
from typing import Any
import uuid

from fastapi import WebSocket


def next_event_version(conn: sqlite3.Connection) -> int:
    """Atomically increment and return the monotonic event_version in SQLite."""
    row = conn.execute("SELECT value FROM app_meta WHERE key = 'event_version'").fetchone()
    current = int(row["value"]) if row else 0
    nxt = current + 1
    conn.execute(
        """
        INSERT INTO app_meta (key, value) VALUES ('event_version', ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (str(nxt),),
    )
    conn.commit()
    return nxt


def get_event_version(conn: sqlite3.Connection) -> int:
    """Return current event_version from SQLite."""
    row = conn.execute("SELECT value FROM app_meta WHERE key = 'event_version'").fetchone()
    return int(row["value"]) if row else 0


def build_event(
    event_type: str,
    entity_id: str,
    version: int,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a versioned WebSocket event envelope."""
    return {
        "event_id": f"evt_{uuid.uuid4().hex[:12]}",
        "event_type": event_type,
        "entity_id": entity_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": version,
        "payload": payload or {},
    }


class ConnectionManager:
    """Thread/async-safe registry of active WebSocket clients with timed sends."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def broadcast(self, message: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections)
        if not targets:
            return
        dead: list[WebSocket] = []
        for ws in targets:
            try:
                await asyncio.wait_for(ws.send_json(message), timeout=1.5)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections.discard(ws)


ws_manager = ConnectionManager()
