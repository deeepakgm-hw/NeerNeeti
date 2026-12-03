"""API integration tests for Stage M1 Land Map endpoints and migrations."""

from pathlib import Path
import sqlite3
import pytest
from fastapi.testclient import TestClient

from app.db import init_db
from app.engine.geo import haversine_m, offsets_to_ring, polygon_area_m2
from app.main import app
from app.seed import seed_if_empty


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_map.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def test_get_map_seed_areas_and_far_flags(client: TestClient) -> None:
    resp = client.get("/api/map")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["plots"]) == 6
    assert data["borewell"]["lat"] == pytest.approx(14.4644, abs=1e-6)

    far = [p["id"] for p in data["plots"] if p["far_from_borewell"]]
    assert set(far) == {"E", "F"}

    for p in data["plots"]:
        assert p["geometry"]["type"] == "Polygon"
        ring = p["geometry"]["coordinates"][0]
        _, poly_acres = polygon_area_m2(ring)
        assert abs(poly_acres - p["area_acre"]) / p["area_acre"] < 0.02


def test_put_borewell_moves_seed_polygons_and_preserves_distances(client: TestClient) -> None:
    before = client.get("/api/map").json()
    by_id_before = {p["id"]: p for p in before["plots"]}
    d_ab_before = haversine_m(
        by_id_before["A"]["centroid"]["lat"],
        by_id_before["A"]["centroid"]["lng"],
        by_id_before["B"]["centroid"]["lat"],
        by_id_before["B"]["centroid"]["lng"],
    )

    new_lat, new_lng = 14.5000, 75.9500
    moved = client.put("/api/borewell", json={"lat": new_lat, "lng": new_lng, "label": "Farm Borewell"})
    assert moved.status_code == 200
    m_data = moved.json()
    assert m_data["borewell"]["label"] == "Farm Borewell"

    by_id_after = {p["id"]: p for p in m_data["plots"]}
    for pid, p_after in by_id_after.items():
        assert abs(p_after["distance_m"] - by_id_before[pid]["distance_m"]) / by_id_before[pid]["distance_m"] < 0.01
        _, area_after = polygon_area_m2(p_after["geometry"]["coordinates"][0])
        assert abs(area_after - by_id_before[pid]["area_acre"]) / by_id_before[pid]["area_acre"] < 0.02

    d_ab_after = haversine_m(
        by_id_after["A"]["centroid"]["lat"],
        by_id_after["A"]["centroid"]["lng"],
        by_id_after["B"]["centroid"]["lat"],
        by_id_after["B"]["centroid"]["lng"],
    )
    assert abs(d_ab_after - d_ab_before) / d_ab_before < 0.01


def test_post_polygon_recomputes_area_and_rejects_invalid(client: TestClient) -> None:
    # Valid 100m x 100m (~2.471 acres)
    ring = offsets_to_ring(14.4644, 75.9218, 20.0, 120.0, 20.0, 120.0)
    ok = client.post(
        "/api/plots/E/polygon",
        json={"geometry": {"type": "Polygon", "coordinates": [ring]}},
    )
    assert ok.status_code == 200
    e_plot = ok.json()
    assert e_plot["geometry_source"] == "user"
    assert abs(e_plot["area_acre"] - 2.471) / 2.471 < 0.02

    # Self-intersecting bowtie -> 422
    bowtie = [
        [75.920, 14.460],
        [75.922, 14.462],
        [75.922, 14.460],
        [75.920, 14.462],
        [75.920, 14.460],
    ]
    bad1 = client.post(
        "/api/plots/E/polygon",
        json={"geometry": {"type": "Polygon", "coordinates": [bowtie]}},
    )
    assert bad1.status_code == 422
    assert "self-intersect" in bad1.json()["detail"]

    # Tiny polygon (< 0.05 acres) -> 422
    tiny = offsets_to_ring(14.4644, 75.9218, 0.0, 5.0, 0.0, 5.0)
    bad2 = client.post(
        "/api/plots/E/polygon",
        json={"geometry": {"type": "Polygon", "coordinates": [tiny]}},
    )
    assert bad2.status_code == 422
    assert "0.05 acres" in bad2.json()["detail"]


def test_create_plot_flows_into_plan_and_reset_restores(client: TestClient) -> None:
    ring = offsets_to_ring(14.4644, 75.9218, 300.0, 363.6, 0.0, 63.6)
    created = client.post(
        "/api/plots",
        json={
            "farmer": "Kiran",
            "crop_key": "tomato",
            "soil_key": "red_loam",
            "stage": "mid",
            "geometry": {"type": "Polygon", "coordinates": [ring]},
            "conveyance_type": "pipe",
        },
    )
    assert created.status_code == 200
    new_plot = created.json()
    assert new_plot["id"] == "G"
    assert new_plot["geometry_source"] == "user"

    plan = client.post("/api/plan").json()
    assert len(plan["plots"]) == 7
    assert any(p["id"] == "G" and p["farmer"] == "Kiran" for p in plan["plots"])

    assert client.post("/api/reset").status_code == 200
    m_after = client.get("/api/map").json()
    assert len(m_after["plots"]) == 6
    assert m_after["borewell"]["lat"] == pytest.approx(14.4644, abs=1e-6)


def test_migration_is_idempotent(tmp_path: Path) -> None:
    db_file = tmp_path / "idempotent.db"
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    init_db(conn)
    seed_if_empty(conn)
    init_db(conn)
    seed_if_empty(conn)
    assert conn.execute("SELECT COUNT(*) FROM plots").fetchone()[0] == 6
    conn.close()
