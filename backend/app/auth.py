"""Lightweight local authentication and session helpers for NeerNeeti.

Designed for offline/demo hackathon use: uses Python stdlib hashlib.scrypt
for PIN hashing and SQLite-backed opaque session tokens. Not intended as
production internet-facing identity security.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets
import sqlite3
from typing import Any

from fastapi import Cookie, Header, HTTPException, status

SESSION_COOKIE_NAME = "nn_session"
SESSION_TTL_HOURS = 24


def hash_pin(pin: str) -> str:
    """Hash a local PIN using scrypt with a 16-byte random salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_pin(pin: str, stored: str) -> bool:
    """Verify a PIN against a stored scrypt$salt$hash string."""
    try:
        scheme, salt_hex, hash_hex = stored.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except ValueError:
        return False
    candidate = hashlib.scrypt(pin.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return hmac.compare_digest(candidate, expected)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_session(conn: sqlite3.Connection, farmer_id: str, role: str) -> str:
    """Create a persistent local session and return the raw bearer/cookie token."""
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=SESSION_TTL_HOURS)
    conn.execute(
        """
        INSERT INTO sessions (token_hash, farmer_id, role, created_at, expires_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (_hash_token(raw_token), farmer_id, role, now.isoformat(), expires.isoformat()),
    )
    conn.commit()
    return raw_token


def delete_session(conn: sqlite3.Connection, raw_token: str | None) -> None:
    """Remove a session token if present."""
    if not raw_token:
        return
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(raw_token),))
    conn.commit()


def extract_token(
    cookie_token: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    authorization: str | None = Header(default=None),
) -> str | None:
    """Extract session token from Authorization Bearer header or HttpOnly cookie."""
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return cookie_token


def get_session_user(
    conn: sqlite3.Connection,
    raw_token: str | None,
) -> dict[str, Any] | None:
    """Resolve an active session token to user + linked plot_id, or None."""
    if not raw_token:
        return None
    row = conn.execute(
        """
        SELECT s.farmer_id, s.role, s.expires_at, f.name, f.status
        FROM sessions s
        JOIN farmers f ON f.id = s.farmer_id
        WHERE s.token_hash = ?
        """,
        (_hash_token(raw_token),),
    ).fetchone()
    if not row:
        return None
    if row["status"] != "active":
        return None
    try:
        if datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc):
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(raw_token),))
            conn.commit()
            return None
    except ValueError:
        return None

    plot_row = conn.execute(
        "SELECT id FROM plots WHERE farmer_id = ? AND status = 'active' ORDER BY id LIMIT 1",
        (row["farmer_id"],),
    ).fetchone()
    return {
        "farmer_id": row["farmer_id"],
        "name": row["name"],
        "role": row["role"],
        "plot_id": plot_row["id"] if plot_row else None,
    }


def is_auth_required() -> bool:
    """Return True when strict auth enforcement is enabled via NEERNEETI_REQUIRE_AUTH=1."""
    return os.environ.get("NEERNEETI_REQUIRE_AUTH", "0") == "1"


def is_demo_mode() -> bool:
    """Return True when 1-tap demo role switching is enabled (default on)."""
    return os.environ.get("NEERNEETI_DEMO_MODE", "1") == "1"


def require_coordinator(
    conn: sqlite3.Connection,
    raw_token: str | None,
) -> dict[str, Any] | None:
    """Enforce coordinator role when a session is present or NEERNEETI_REQUIRE_AUTH=1."""
    user = get_session_user(conn, raw_token)
    if user is None:
        if is_auth_required():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )
        return None
    if user["role"] != "coordinator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Coordinator role required",
        )
    return user


def require_plot_actor(
    conn: sqlite3.Connection,
    raw_token: str | None,
    plot_id: str,
) -> dict[str, Any] | None:
    """Allow coordinator or the farmer owning plot_id."""
    user = get_session_user(conn, raw_token)
    if user is None:
        if is_auth_required():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )
        return None
    if user["role"] == "coordinator":
        return user
    if user["role"] == "farmer" and user["plot_id"] == plot_id:
        return user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Not permitted to act for another farmer's plot",
    )
