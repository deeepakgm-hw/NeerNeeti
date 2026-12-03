"""API integration tests using FastAPI TestClient (httpx)."""

import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_neerneeti.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def test_generate_and_get_plan(client: TestClient) -> None:
    resp = client.post("/api/plan", json={"ledger_days": 14})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "draft"
    assert data["weather_source"] in ("live", "cache", "sample")
    assert data["quorum"] == 4
    assert set(data["weights"].keys()) == {"M", "G", "C", "R", "T"}
    assert len(data["plots"]) == 6
    assert data["supply_summary"]["supply_L"] > 0

    for p in data["plots"]:
        assert p["reason_en"]
        assert p["reason_kn"]
        assert p["tier"] in ("Critical", "High", "Medium", "Low")
        assert p["confidence"] in ("High", "Medium", "Low")

    fetched = client.get(f"/api/plan/{data['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == data["id"]


def test_soil_update_changes_plan_and_reset_restores(client: TestClient) -> None:
    p1 = client.post("/api/plan").json()
    e_before = next(p for p in p1["plots"] if p["id"] == "E")

    upd = client.post("/api/soil-update", json={"plot_id": "E", "choice": "crumbles"})
    assert upd.status_code == 200
    assert upd.json()["confidence"] == "Medium"

    p2 = client.post("/api/plan").json()
    e_after = next(p for p in p2["plots"] if p["id"] == "E")
    assert e_after["need"] > e_before["need"]
    assert e_after["confidence"] == "Medium"

    rst = client.post("/api/reset")
    assert rst.status_code == 200
    p3 = client.post("/api/plan").json()
    e_reset = next(p for p in p3["plots"] if p["id"] == "E")
    assert e_reset["dr_mm"] == e_before["dr_mm"]


def test_confirm_plan_quorum_rule(client: TestClient) -> None:
    plan = client.post("/api/plan").json()
    plan_id = plan["id"]

    # Only 3 agrees -> 400
    bad = client.post(
        f"/api/plan/{plan_id}/confirm",
        json={
            "votes": [
                {"plot_id": "A", "vote": "agree"},
                {"plot_id": "B", "vote": "agree"},
                {"plot_id": "C", "vote": "agree"},
                {"plot_id": "D", "vote": "concern", "concern": "Too short"},
            ]
        },
    )
    assert bad.status_code == 400

    # 4 agrees -> confirmed
    good = client.post(
        f"/api/plan/{plan_id}/confirm",
        json={
            "votes": [
                {"plot_id": "A", "vote": "agree"},
                {"plot_id": "B", "vote": "agree"},
                {"plot_id": "C", "vote": "agree"},
                {"plot_id": "D", "vote": "agree"},
            ]
        },
    )
    assert good.status_code == 200
    confirmed = good.json()
    assert confirmed["status"] == "confirmed"
    assert confirmed["agree_count"] == 4
    assert confirmed["quorum"] == 4

    # Log deliveries for confirmed plan
    deliv = client.post(
        "/api/deliveries",
        json={
            "date": "2026-12-03",
            "items": [
                {
                    "plot_id": p["id"],
                    "requested_L": p["demand_L"],
                    "allocated_L": p["litres"],
                    "delivered_L": p["litres"],
                    "note": "sabha-confirmed",
                }
                for p in confirmed["plots"]
            ],
        },
    )
    assert deliv.status_code == 200
    assert deliv.json()["logged"] == 6


def test_ledger_and_weather(client: TestClient) -> None:
    w = client.get("/api/weather")
    assert w.status_code == 200
    assert w.json()["source"] in ("live", "cache", "sample")

    l7 = client.get("/api/ledger?days=7")
    assert l7.status_code == 200
    assert l7.json()["days"] == 7
    assert len(l7.json()["pots"]) == 6
    savitha = next(p for p in l7.json()["pots"] if p["plot_id"] == "D")
    assert savitha["nudge"] > 0


def test_nudge_cap_change_updates_next_plan(client: TestClient) -> None:
    client.put("/api/settings", json={"nudge_cap": 0.0})
    p0 = client.post("/api/plan").json()
    d0 = next(p for p in p0["plots"] if p["id"] == "D")
    assert d0["nudge"] == 0.0

    client.put("/api/settings", json={"nudge_cap": 0.15})
    p15 = client.post("/api/plan").json()
    d15 = next(p for p in p15["plots"] if p["id"] == "D")
    assert d15["nudge"] > d0["nudge"]
    assert d15["priority"] > d0["priority"]


def test_full_demo_path_end_to_end(client: TestClient) -> None:
    """Exercise the entire hackathon demo path via API."""
    # 1. Initial plan
    base = client.post("/api/plan").json()
    assert len(base["plots"]) == 6

    # 2. Touch the soil on E
    soil = client.post("/api/soil-update", json={"plot_id": "E", "choice": "crumbles"})
    assert soil.status_code == 200

    # 3. Refresh plan
    refreshed = client.post("/api/plan").json()
    assert refreshed["id"] != base["id"]

    # 4. Trigger 30% shortage
    shortage = client.post(
        f"/api/plan/{refreshed['id']}/replan",
        json={"type": "shortage", "params": {"pct": 0.30}, "at_time_min": 485},
    ).json()
    assert len(shortage["receipts"]) > 0

    # 5. Ledger
    ledger = client.get("/api/ledger?days=14").json()
    assert len(ledger["pots"]) == 6

    # 6. Sabha confirm with 4 agrees
    confirmed = client.post(
        f"/api/plan/{refreshed['id']}/confirm",
        json={"votes": [{"plot_id": pid, "vote": "agree"} for pid in ("A", "B", "F", "D")]},
    ).json()
    assert confirmed["status"] == "confirmed"

    # 7. Reset demo data
    assert client.post("/api/reset").json()["status"] == "reset"
