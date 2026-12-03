"""Tests for dynamic farmers, N-farmer planning & quorum, local scrypt auth, and WebSocket sync."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.engine.allocator import allocate_water
from app.engine.quorum import compute_quorum
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_neerneeti.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    monkeypatch.setenv("NEERNEETI_REQUIRE_AUTH", "0")
    monkeypatch.setenv("NEERNEETI_DEMO_MODE", "1")
    with TestClient(app) as c:
        yield c


def test_dynamic_quorum_values():
    assert compute_quorum(0) == 0
    assert compute_quorum(1) == 1
    assert compute_quorum(2) == 2
    assert compute_quorum(6) == 4
    assert compute_quorum(7) == 4
    assert compute_quorum(8) == 5
    assert compute_quorum(10) == 6


@pytest.mark.parametrize("n", [1, 2, 6, 10, 20])
def test_allocator_supports_variable_n(n: int):
    demands = {f"P{i}": 1500.0 for i in range(1, n + 1)}
    priorities = {f"P{i}": 0.4 + 0.02 * i for i in range(1, n + 1)}
    alloc = allocate_water(demands, priorities, supply_L=12000.0)
    assert len(alloc) == n
    assert sum(alloc.values()) <= 12000.0 + 1e-6


def test_unmapped_farmer_lifecycle_and_frozen_quorum(client: TestClient):
    # Create initial 6-farmer plan -> quorum = 4
    p6 = client.post("/api/plan").json()
    assert p6["quorum"] == 4
    assert len(p6["plots"]) == 6

    # Add 7th farmer WITHOUT polygon
    res = client.post(
        "/api/plots",
        json={
            "farmer": "Ramesh",
            "crop_key": "ragi",
            "soil_key": "red_loam",
            "stage": "development",
            "area_acre": 1.2,
            "conveyance_type": "channel",
            "phone": "9876543210",
            "notes": "New borewell member",
        },
    )
    assert res.status_code == 200
    created = res.json()
    assert created["id"] == "G"
    assert created["unmapped"] is True
    assert created["geometry"] is None
    assert created["distance_source"] == "estimated"
    assert created["distance_m"] > 0

    # Existing plan p6 MUST stay frozen at quorum=4 and 6 participants
    p6_after = client.get(f"/api/plan/{p6['id']}").json()
    assert p6_after["quorum"] == 4
    assert len(p6_after["participant_ids"]) == 6

    # New plan includes G (N=7 -> quorum=4)
    p7 = client.post("/api/plan").json()
    assert len(p7["plots"]) == 7
    assert p7["quorum"] == 4

    # Add 8th farmer -> N=8 -> quorum=5
    res8 = client.post(
        "/api/plots",
        json={
            "farmer": "Savita",
            "crop_key": "maize",
            "soil_key": "red_loam",
            "stage": "mid",
            "area_acre": 1.0,
        },
    )
    assert res8.status_code == 200
    p8 = client.post("/api/plan").json()
    assert len(p8["plots"]) == 8
    assert p8["quorum"] == 5

    # Soft-deactivate Farmer G; verify excluded from next plan, passbook hash chain stays valid
    deact = client.patch("/api/farmers/F-G/status", json={"status": "inactive"})
    assert deact.status_code == 200
    p7_again = client.post("/api/plan").json()
    assert all(p["id"] != "G" for p in p7_again["plots"])
    assert len(p7_again["plots"]) == 7

    verify = client.get("/api/passbook/verify").json()
    assert verify["valid"] is True


def test_auth_rbac_and_pin_verification(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_auth.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    monkeypatch.setenv("NEERNEETI_REQUIRE_AUTH", "1")
    monkeypatch.setenv("NEERNEETI_DEMO_MODE", "1")

    with TestClient(app) as c:
        # Unauthenticated coordinator action rejected with 401
        unauth = c.post(
            "/api/plots",
            json={
                "farmer": "Unauthorized",
                "crop_key": "ragi",
                "soil_key": "red_loam",
                "stage": "development",
                "area_acre": 1.0,
            },
        )
        assert unauth.status_code == 401

        # Invalid PIN rejected
        bad = c.post("/api/auth/login", json={"farmer_id": "F-A", "pin": "9999"})
        assert bad.status_code == 401

        # Farmer A login succeeds
        ok_a = c.post("/api/auth/login", json={"farmer_id": "F-A", "pin": "1234"})
        assert ok_a.status_code == 200
        tok_a = ok_a.json()["token"]
        headers_a = {"Authorization": f"Bearer {tok_a}"}

        plan = c.post("/api/plan").json()
        # Farmer A can vote on own plot A
        v_a = c.post(
            f"/api/plan/{plan['id']}/vote",
            json={"plot_id": "A", "vote": "agree"},
            headers=headers_a,
        )
        assert v_a.status_code == 200
        assert v_a.json()["agree_count"] == 1

        # Farmer A CANNOT vote on plot B or confirm plan
        v_b = c.post(
            f"/api/plan/{plan['id']}/vote",
            json={"plot_id": "B", "vote": "agree"},
            headers=headers_a,
        )
        assert v_b.status_code == 403
        conf = c.post(
            f"/api/plan/{plan['id']}/confirm",
            json={"votes": []},
            headers=headers_a,
        )
        assert conf.status_code == 403

        # Coordinator login succeeds and can create farmer
        ok_coord = c.post("/api/auth/login", json={"farmer_id": "COORD-1", "pin": "0000"})
        assert ok_coord.status_code == 200
        headers_c = {"Authorization": f"Bearer {ok_coord.json()['token']}"}
        created = c.post(
            "/api/plots",
            json={
                "farmer": "Kaveri",
                "crop_key": "ragi",
                "soil_key": "red_loam",
                "stage": "development",
                "area_acre": 1.0,
            },
            headers=headers_c,
        )
        assert created.status_code == 200


def test_websocket_hello_and_live_broadcast(client: TestClient):
    plan = client.post("/api/plan").json()
    with client.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "hello"
        v0 = hello["version"]

        res = client.post(
            f"/api/plan/{plan['id']}/vote",
            json={"plot_id": "A", "vote": "agree"},
        )
        assert res.status_code == 200

        evt = ws.receive_json()
        assert evt["event_type"] == "sabha.vote_submitted"
        assert evt["version"] > v0
        assert evt["payload"]["plot_id"] == "A"
        assert evt["payload"]["agree_count"] == 1
