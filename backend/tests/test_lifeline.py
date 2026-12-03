"""Unit and API tests for the perennial Lifeline Rule."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.engine.allocator import allocate_water
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_lifeline.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def test_allocator_respects_lifeline_floor_and_supply() -> None:
    demands = {"A": 40_000.0, "F": 100_000.0, "E": 30_000.0}
    priorities = {"A": 0.95, "F": 0.55, "E": 0.40}
    # Without lifeline, F gets less than 30,000 under 50,000 supply
    no_life = allocate_water(demands, priorities, 50_000.0)
    with_life = allocate_water(
        demands,
        priorities,
        50_000.0,
        min_allocations_L={"F": 30_000.0},
    )
    assert with_life["F"] >= 30_000.0
    assert with_life["F"] >= no_life["F"]
    assert sum(with_life.values()) <= 50_000.0


def test_lifeline_setting_api_protects_areca(client: TestClient) -> None:
    base = client.post("/api/plan").json()
    assert base["lifeline_pct"] == 0.0
    f_base = next(p for p in base["plots"] if p["id"] == "F")
    assert f_base["is_perennial"] is True

    # Enable 25% lifeline for perennials (areca)
    upd = client.put("/api/settings", json={"lifeline_pct": 0.25})
    assert upd.status_code == 200
    assert upd.json()["lifeline_pct"] == 0.25

    plan2 = client.post("/api/plan").json()
    assert plan2["lifeline_pct"] == 0.25
    f_after = next(p for p in plan2["plots"] if p["id"] == "F")
    assert f_after["lifeline_min_L"] > 0.0
    assert f_after["litres"] >= f_base["litres"]
