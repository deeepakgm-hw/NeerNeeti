"""Independent Final Hackathon Readiness Audit: Security, Allocation Properties, Agri-Intel, GIS & Performance."""

from concurrent.futures import ThreadPoolExecutor
import sqlite3
import time

from fastapi.testclient import TestClient
import pytest

from app.main import app


@pytest.fixture()
def audit_client(monkeypatch, tmp_path):
    db_file = tmp_path / "audit.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        yield c, db_file


def _auth(c: TestClient, name: str, email: str) -> tuple[str, str]:
    r = c.post("/api/groups/auth/bridge", json={"name": name, "email": email})
    assert r.status_code == 200
    d = r.json()
    return d["token"], d["farmer"]["farmer_id"]


def _h(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_security_auth_isolation_and_sqli(audit_client):
    c, _ = audit_client
    # 1. Unauthenticated requests blocked (401)
    for ep in [
        "/api/groups",
        "/api/groups/my-parcels",
        "/api/groups/my/report",
        "/api/agri/sahay/overview",
    ]:
        assert c.get(ep).status_code == 401

    tok_a, _ = _auth(c, "Owner A", "ownera@example.com")
    tok_b, _ = _auth(c, "Attacker B", "attackerb@example.com")

    pa = c.post(
        "/api/groups/my-parcels",
        headers=_h(tok_a),
        json={"name": "A'; DROP TABLE plots;--", "area_acre": 1.5, "crop_key": "ragi", "soil_key": "red_loam", "stage": "mid"},
    )
    assert pa.status_code == 201
    pid_a = pa.json()["id"]

    # 2. Cross-farmer parcel isolation (403)
    assert (
        c.patch(
            f"/api/groups/my-parcels/{pid_a}/geometry",
            headers=_h(tok_b),
            json={"geometry": {"type": "Polygon", "coordinates": [[[75.9, 14.4], [75.91, 14.4], [75.91, 14.41], [75.9, 14.41], [75.9, 14.4]]]}},
        ).status_code
        == 403
    )
    assert (
        c.post(
            "/api/agri/crops",
            headers=_h(tok_b),
            json={"parcel_id": pid_a, "crop_key": "ragi", "stage": "mid", "cultivated_area_acre": 1.0},
        ).status_code
        == 403
    )

    # 3. Group isolation & SQLi safety
    ga = c.post("/api/groups", headers=_h(tok_a), json={"name": "Group ' OR 1=1 --", "parcel_id": pid_a})
    assert ga.status_code == 201
    gid = ga.json()["group"]["id"]
    assert c.get(f"/api/groups/{gid}", headers=_h(tok_b)).status_code == 403
    assert c.post(f"/api/groups/{gid}/sessions/start", headers=_h(tok_b)).status_code == 403


def test_allocation_properties_and_constraints(audit_client):
    c, _ = audit_client
    tok_a, _ = _auth(c, "Coord A", "ca@example.com")
    tok_b, _ = _auth(c, "Member B", "mb@example.com")

    pa = c.post(
        "/api/groups/my-parcels",
        headers=_h(tok_a),
        json={
            "name": "Head Plot",
            "area_acre": 3.0,
            "crop_key": "paddy",
            "soil_key": "red_loam",
            "stage": "mid",
            "geometry": {"type": "Polygon", "coordinates": [[[76.891, 12.525], [76.892, 12.525], [76.892, 12.526], [76.891, 12.526], [76.891, 12.525]]]},
        },
    ).json()
    pb = c.post(
        "/api/groups/my-parcels",
        headers=_h(tok_b),
        json={
            "name": "Tail Perennial",
            "area_acre": 2.0,
            "crop_key": "areca",
            "soil_key": "red_loam",
            "stage": "mid",
            "geometry": {"type": "Polygon", "coordinates": [[[76.895, 12.528], [76.896, 12.528], [76.896, 12.529], [76.895, 12.529], [76.895, 12.528]]]},
        },
    ).json()

    grp = c.post(
        "/api/groups",
        headers=_h(tok_a),
        json={
            "name": "Constraint Test Group",
            "source_lat": 12.5255,
            "source_lng": 76.8915,
            "capacity_lpm": 200.0,
            "stock_L": 30000.0, # Intentionally scarce (< total demand)
            "parcel_id": pa["id"],
            "tail_end_shield": True,
            "lifeline_pct": 0.25,
        },
    ).json()["group"]["id"]

    inv = c.post(f"/api/groups/{gid_or(grp)}/invitations", headers=_h(tok_a), json={"max_uses": 5}).json()
    jr = c.post(f"/api/invitations/{inv['invite_token']}/join", headers=_h(tok_b), json={"parcel_id": pb["id"]}).json()
    c.post(f"/api/groups/{grp}/requests/{jr['request_id']}/approve", headers=_h(tok_a))

    # Run 1
    s1 = c.post(f"/api/groups/{grp}/sessions/start", headers=_h(tok_a)).json()
    p1 = s1["latest_allocation"]["plan"]
    total_alloc_1 = sum(p["litres"] for p in p1["plots"])
    assert total_alloc_1 <= p1["supply_summary"]["supply_L"] + 1e-3
    assert p1["supply_summary"]["total_demand_L"] > p1["supply_summary"]["supply_L"]

    # Shortage replanning preserves supply cap
    rep = c.post(f"/api/groups/{grp}/replan", headers=_h(tok_a), json={"type": "shortage", "params": {"pct": 30}}).json()
    p_short = rep["latest_allocation"]["plan"]
    assert sum(p["litres"] for p in p_short["plots"]) <= p_short["supply_summary"]["supply_L"] + 1e-3


def gid_or(x: str) -> str:
    return x


def test_agri_intelligence_and_gis_validation(audit_client):
    c, _ = audit_client
    tok, _ = _auth(c, "Agri Tester", "agritest@example.com")
    p = c.post(
        "/api/groups/my-parcels",
        headers=_h(tok),
        json={"name": "Empty Soil Plot", "area_acre": 1.0, "crop_key": "ragi", "soil_key": "red_loam", "stage": "mid"},
    ).json()

    # Mrida never fabricates missing pH/NPK
    mrida = c.get(f"/api/agri/mrida/recommendations?parcel_id={p['id']}", headers=_h(tok)).json()
    assert mrida["status"] == "insufficient_data"
    assert "soil_profile" in mrida["missing_fields"]

    # Fasal discloses assumptions & disclaimer
    fasal = c.get(f"/api/agri/fasal/recommendations?parcel_id={p['id']}", headers=_h(tok)).json()
    assert "disclaimer" in fasal
    assert all("reasons" in rec and "risk" in rec for rec in fasal["recommendations"])

    # Ritu provenance
    ritu = c.get("/api/agri/ritu/weather").json()
    assert ritu["source"] in {"live", "cache", "sample"}
    assert "disclaimer" in ritu

    # Sahay scheme links
    sahay = c.get("/api/agri/sahay/overview", headers=_h(tok)).json()
    assert all(s["official_url"].startswith("https://") for s in sahay["schemes"])

    # GIS rejects invalid polygon (< 3 vertices)
    bad_geo = c.patch(
        f"/api/groups/my-parcels/{p['id']}/geometry",
        headers=_h(tok),
        json={"geometry": {"type": "Polygon", "coordinates": [[[75.9, 14.4], [75.91, 14.4]]]}},
    )
    assert bad_geo.status_code == 400


def test_performance_timings_and_concurrency(audit_client):
    c, _ = audit_client
    t0 = time.perf_counter()
    tok, _ = _auth(c, "Perf Farmer", "perf@example.com")
    auth_ms = (time.perf_counter() - t0) * 1000

    p = c.post(
        "/api/groups/my-parcels",
        headers=_h(tok),
        json={"name": "Perf Plot", "area_acre": 1.5, "crop_key": "ragi", "soil_key": "red_loam", "stage": "mid"},
    ).json()
    gid = c.post("/api/groups", headers=_h(tok), json={"name": "Perf Group", "parcel_id": p["id"]}).json()["group"]["id"]

    t1 = time.perf_counter()
    ses = c.post(f"/api/groups/{gid}/sessions/start", headers=_h(tok))
    alloc_ms = (time.perf_counter() - t1) * 1000
    assert ses.status_code == 200
    assert auth_ms < 2000
    assert alloc_ms < 3000

    def _read_group(_i):
        return c.get(f"/api/groups/{gid}", headers=_h(tok)).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(_read_group, range(12)))
    assert all(code == 200 for code in codes)
    print(f"AUDIT_TIMINGS auth_ms={auth_ms:.1f} alloc_ms={alloc_ms:.1f} concurrent_12=200")
