"""Unit and API tests for PowerPulse replanning invariants."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.engine.replan import replan_from_event
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_replan.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def test_replan_shortage_invariants(client: TestClient) -> None:
    """Litres delivered before event are preserved, total <= remaining supply + delivered, receipts accurate."""
    base = client.post("/api/plan").json()
    res = replan_from_event(
        plots_data=base["plots"],
        power_windows=[tuple(w) for w in base["supply_summary"]["windows"]],
        pump_rate_lpm=base["supply_summary"]["pump_rate_lpm"],
        stock_L=base["supply_summary"]["stock_L"],
        event_type="shortage",
        params={"pct": 0.30},
        at_time_min=485,
    )

    total_after = sum(p["litres"] for p in res["plots"])
    assert total_after <= res["delivered_before_total_L"] + res["remaining_supply_L"] + 1e-6

    for p in res["plots"]:
        assert p["litres"] >= p["delivered_before_L"] - 1e-6

    before_map = {p["id"]: p["litres"] for p in base["plots"]}
    expected_changed = {
        p["id"]
        for p in res["plots"]
        if abs(p["litres"] - before_map[p["id"]]) >= 100.0
    }
    receipt_plots = {r["plot"] for r in res["receipts"]}
    assert receipt_plots == expected_changed
    assert len(receipt_plots) > 0


def test_replan_power_cut_never_schedules_inside_cut(client: TestClient) -> None:
    """Power cut from 08:05 (485) to 08:30 (510) never schedules inside [485, 510]."""
    base = client.post("/api/plan").json()
    cut_start, cut_end = 485, 510
    resp = client.post(
        f"/api/plan/{base['id']}/replan",
        json={
            "type": "power_cut",
            "params": {"cut_start_min": cut_start, "cut_end_min": cut_end},
            "at_time_min": cut_start,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["replan_event"]["type"] == "power_cut"

    for p in data["plots"]:
        for s, e in p["slots"]:
            assert e <= cut_start + 1e-6 or s >= cut_end - 1e-6, (
                f"Plot {p['id']} slot {[s, e]} overlaps cut {[cut_start, cut_end]}"
            )


def test_replan_shortage_api_endpoint(client: TestClient) -> None:
    base = client.post("/api/plan").json()
    resp = client.post(
        f"/api/plan/{base['id']}/replan",
        json={"type": "shortage", "params": {"pct": 0.30}, "at_time_min": 485},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["supply_summary"]["supply_L"] < base["supply_summary"]["supply_L"]
    assert len(data["receipts"]) > 0
