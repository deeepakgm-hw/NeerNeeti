"""Unit and API tests for the tamper-evident SHA-256 delivery passbook."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.engine.passbook import GENESIS_HASH, compute_delivery_hash, verify_hash_chain
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_passbook.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def test_hash_chain_unit_valid_and_tamper() -> None:
    h1 = compute_delivery_hash(GENESIS_HASH, "2026-12-01", "A", 20000, 18000, 18000, "ok")
    h2 = compute_delivery_hash(h1, "2026-12-02", "B", 15000, 15000, 14000, "ok")
    rows = [
        {"id": 1, "prev_hash": GENESIS_HASH, "entry_hash": h1, "date": "2026-12-01", "plot_id": "A", "requested_L": 20000, "allocated_L": 18000, "delivered_L": 18000, "note": "ok"},
        {"id": 2, "prev_hash": h1, "entry_hash": h2, "date": "2026-12-02", "plot_id": "B", "requested_L": 15000, "allocated_L": 15000, "delivered_L": 14000, "note": "ok"},
    ]
    ok = verify_hash_chain(rows)
    assert ok["valid"] is True
    assert ok["checked_count"] == 2

    rows[1]["delivered_L"] = 19000
    bad = verify_hash_chain(rows)
    assert bad["valid"] is False
    assert bad["broken_index"] == 1
    assert bad["broken_id"] == 2


def test_passbook_verify_tamper_and_reset_api(client: TestClient) -> None:
    v1 = client.get("/api/passbook/verify").json()
    assert v1["valid"] is True
    assert v1["total_count"] == 84

    # Log a new delivery -> chain remains valid
    d = client.post(
        "/api/deliveries",
        json={
            "date": "2026-12-03",
            "items": [
                {"plot_id": "A", "requested_L": 20000, "allocated_L": 18000, "delivered_L": 18000, "note": "sabha"},
            ],
        },
    )
    assert d.status_code == 200
    v2 = client.get("/api/passbook/verify").json()
    assert v2["valid"] is True
    assert v2["total_count"] == 85

    # Demo-only tamper -> verification catches exact broken row
    tamp = client.post("/api/passbook/tamper-demo").json()
    v3 = client.get("/api/passbook/verify").json()
    assert v3["valid"] is False
    assert v3["broken_id"] == tamp["row_id"]

    # Reset restores clean chain
    client.post("/api/reset")
    v4 = client.get("/api/passbook/verify").json()
    assert v4["valid"] is True
    assert v4["total_count"] == 84
