"""Unit and API tests for Tail-End Shield conveyance loss."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.engine.conveyance import compute_conveyance_factor
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_shield.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def test_conveyance_factor_rules() -> None:
    assert compute_conveyance_factor(340.0, "channel", enabled=False) == (0.0, 1.0)

    loss_near, fac_near = compute_conveyance_factor(80.0, "channel", enabled=True)
    loss_far, fac_far = compute_conveyance_factor(340.0, "channel", enabled=True)
    assert 0.0 < loss_near < loss_far <= 0.35
    assert abs(loss_far + fac_far - 1.0) < 1e-6

    loss_pipe, _ = compute_conveyance_factor(340.0, "pipe", enabled=True)
    assert loss_pipe < loss_far
    assert loss_pipe <= 0.10


def test_tail_end_shield_toggle_api(client: TestClient) -> None:
    p_off = client.post("/api/plan").json()
    assert p_off["tail_end_shield"] is False
    f_off = next(p for p in p_off["plots"] if p["id"] == "F")
    assert f_off["field_litres"] == f_off["litres"]
    assert f_off["conveyance_loss_L"] == 0.0

    upd = client.put("/api/settings", json={"tail_end_shield": True})
    assert upd.status_code == 200
    assert upd.json()["tail_end_shield"] is True

    p_on = client.post("/api/plan").json()
    assert p_on["tail_end_shield"] is True
    f_on = next(p for p in p_on["plots"] if p["id"] == "F")
    assert f_on["delivery_factor"] < 1.0
    assert f_on["field_litres"] < f_on["litres"]
    assert f_on["conveyance_loss_L"] > 0.0
    assert f_on["pump_demand_L"] > f_on["demand_L"]
