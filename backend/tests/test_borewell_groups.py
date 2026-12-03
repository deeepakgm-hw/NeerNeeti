"""Regression & security tests for NeerNeeti Real-Time Community Borewell Sharing Network."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile

from fastapi.testclient import TestClient
import pytest

from app.db import init_db
from app.main import app


@pytest.fixture()
def client(monkeypatch, tmp_path):
    db_file = tmp_path / "test_groups.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        yield c, db_file


def _auth_farmer(client: TestClient, name: str, email: str, phone: str = "9876543210") -> tuple[str, str]:
    r = client.post(
        "/api/groups/auth/bridge",
        json={"name": name, "email": email, "phone": phone},
    )
    assert r.status_code == 200
    data = r.json()
    return data["token"], data["farmer"]["farmer_id"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_full_multi_farmer_lifecycle_and_security(client):
    c, db_file = client
    tok_a, fid_a = _auth_farmer(c, "Farmer A", "farmera@example.com", "9000000001")
    tok_b, fid_b = _auth_farmer(c, "Farmer B", "farmerb@example.com", "9000000002")
    tok_c, fid_c = _auth_farmer(c, "Farmer C", "farmerc@example.com", "9000000003")

    # 1. Each farmer registers their own parcel (A mapped, B unmapped)
    pa = c.post(
        "/api/groups/my-parcels",
        headers=_headers(tok_a),
        json={
            "name": "Plot A1",
            "area_acre": 1.5,
            "crop_key": "ragi",
            "soil_key": "red_loam",
            "stage": "mid",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[75.921, 14.464], [75.922, 14.464], [75.922, 14.465], [75.921, 14.465], [75.921, 14.464]]],
            },
        },
    ).json()
    pb = c.post(
        "/api/groups/my-parcels",
        headers=_headers(tok_b),
        json={"name": "Plot B1 (Unmapped)", "area_acre": 1.0, "crop_key": "paddy", "soil_key": "red_loam", "stage": "development"},
    ).json()
    assert pa["has_geometry"] is True
    assert pb["has_geometry"] is False

    # 2. Farmer A creates borewell group
    grp = c.post(
        "/api/groups",
        headers=_headers(tok_a),
        json={
            "name": "Green Valley Borewell Network",
            "description": "Shared community borewell",
            "location_label": "Davanagere",
            "source_name": "Borewell 01",
            "source_lat": 14.4644,
            "source_lng": 75.9218,
            "capacity_lpm": 300,
            "stock_L": 108000,
            "parcel_id": pa["id"],
            "tail_end_shield": True,
        },
    )
    assert grp.status_code == 201
    gid = grp.json()["group"]["id"]
    assert grp.json()["my_role"] == "coordinator"

    # 3. Generate invitation & verify raw token is NOT stored in DB
    inv = c.post(f"/api/groups/{gid}/invitations", headers=_headers(tok_a), json={"expires_hours": 48, "max_uses": 5}).json()
    raw_token = inv["invite_token"]
    conn = sqlite3.connect(db_file)
    stored_hashes = [r[0] for r in conn.execute("SELECT token_hash FROM group_invitations").fetchall()]
    conn.close()
    assert raw_token not in stored_hashes

    # 4. Public preview hides private details
    prev = c.get(f"/api/invitations/{raw_token}").json()
    assert prev["status"] == "valid"
    assert prev["group_name"] == "Green Valley Borewell Network"
    assert "9000000001" not in str(prev)
    assert pa["id"] not in str(prev)

    # 5. Farmer B cannot join using Farmer A's parcel (403)
    bad_join = c.post(f"/api/invitations/{raw_token}/join", headers=_headers(tok_b), json={"parcel_id": pa["id"]})
    assert bad_join.status_code == 403

    # 6. Farmer B joins with own parcel; duplicate pending blocked (409)
    j1 = c.post(f"/api/invitations/{raw_token}/join", headers=_headers(tok_b), json={"parcel_id": pb["id"]})
    assert j1.status_code == 201
    req_id = j1.json()["request_id"]
    j2 = c.post(f"/api/invitations/{raw_token}/join", headers=_headers(tok_b), json={"parcel_id": pb["id"]})
    assert j2.status_code == 409

    # 7. Unauthorised Farmer C cannot read group (403) or approve request (403)
    assert c.get(f"/api/groups/{gid}", headers=_headers(tok_c)).status_code == 403
    assert c.post(f"/api/groups/{gid}/requests/{req_id}/approve", headers=_headers(tok_c)).status_code == 403

    # 8. Coordinator approves Farmer B -> ordinary member role only
    app_res = c.post(f"/api/groups/{gid}/requests/{req_id}/approve", headers=_headers(tok_a))
    assert app_res.status_code == 200
    members = {m["farmer_id"]: m for m in app_res.json()["members"]}
    assert members[fid_b]["role"] == "member"
    assert members[fid_b]["distance_m"] is None  # unmapped parcel must NOT invent distance

    # 9. Start sharing session -> runs NeerNeeti allocation engine & creates receipts
    ses_res = c.post(f"/api/groups/{gid}/sessions/start", headers=_headers(tok_a))
    assert ses_res.status_code == 200
    detail = ses_res.json()
    assert detail["current_session"]["status"] == "active"
    assert len(detail["latest_allocation"]["plan"]["plots"]) == 2
    assert len(detail["receipts"]) == 2
    assert detail["receipts"][0]["reported_delivered_L"] is None  # never fakes delivery

    # 10. Soil observation: B can update own parcel, NOT A's parcel
    assert c.post(
        f"/api/groups/{gid}/soil-observations",
        headers=_headers(tok_b),
        json={"parcel_id": pa["id"], "choice": "crumbles"},
    ).status_code == 403
    soil_ok = c.post(
        f"/api/groups/{gid}/soil-observations",
        headers=_headers(tok_b),
        json={"parcel_id": pb["id"], "choice": "crumbles"},
    )
    assert soil_ok.status_code == 200

    # 11. Sabha Mode: open -> vote -> duplicate vote blocked -> explicit confirm
    sab_open = c.post(f"/api/groups/{gid}/sabha/open", headers=_headers(tok_a)).json()
    sab_id = sab_open["sabha"]["id"]
    assert sab_open["sabha"]["quorum_required"] == 2  # floor(2/2)+1 = 2
    assert c.post(f"/api/groups/{gid}/sabha/{sab_id}/vote", headers=_headers(tok_a), json={"vote": "agree"}).status_code == 200
    assert c.post(f"/api/groups/{gid}/sabha/{sab_id}/vote", headers=_headers(tok_a), json={"vote": "agree"}).status_code == 409
    # Confirm fails before quorum
    assert c.post(f"/api/groups/{gid}/sabha/{sab_id}/confirm", headers=_headers(tok_a)).status_code == 409
    assert c.post(f"/api/groups/{gid}/sabha/{sab_id}/vote", headers=_headers(tok_b), json={"vote": "agree"}).status_code == 200
    conf = c.post(f"/api/groups/{gid}/sabha/{sab_id}/confirm", headers=_headers(tok_a))
    assert conf.status_code == 200
    assert conf.json()["sabha"]["status"] == "confirmed"

    # 12. Farmer B leaves group -> historical receipts are preserved
    assert c.post(f"/api/groups/{gid}/leave", headers=_headers(tok_b)).status_code == 200
    after_leave = c.get(f"/api/groups/{gid}", headers=_headers(tok_a)).json()
    assert len(after_leave["members"]) == 1
    assert len(after_leave["receipts"]) == 2

    # 13. Revoked & expired & invalid invitations
    c.post(f"/api/groups/{gid}/invitations/{inv['id']}/revoke", headers=_headers(tok_a))
    assert c.get(f"/api/invitations/{raw_token}").json()["status"] == "revoked"
    assert c.get("/api/invitations/nonexistent_token_xyz").json()["status"] == "invalid"

    # Expired invitation check
    inv2 = c.post(f"/api/groups/{gid}/invitations", headers=_headers(tok_a), json={"expires_hours": 1, "max_uses": 5}).json()
    conn = sqlite3.connect(db_file)
    past = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    conn.execute("UPDATE group_invitations SET expires_at = ? WHERE id = ?", (past, inv2["id"]))
    conn.commit()
    conn.close()
    assert c.get(f"/api/invitations/{inv2['invite_token']}").json()["status"] == "expired"


@pytest.mark.parametrize("n_farmers", [1, 2, 6, 10, 20])
def test_variable_farmer_counts_allocation(client, n_farmers):
    c, _ = client
    tok_coord, _ = _auth_farmer(c, "Coord", f"coord_{n_farmers}@example.com")
    p_coord = c.post(
        "/api/groups/my-parcels",
        headers=_headers(tok_coord),
        json={"name": "Coord Plot", "area_acre": 1.0, "crop_key": "ragi", "soil_key": "red_loam", "stage": "mid"},
    ).json()
    gid = c.post(
        "/api/groups",
        headers=_headers(tok_coord),
        json={"name": f"Group {n_farmers}", "parcel_id": p_coord["id"]},
    ).json()["group"]["id"]
    raw_tok = c.post(f"/api/groups/{gid}/invitations", headers=_headers(tok_coord), json={"max_uses": 50}).json()["invite_token"]

    for i in range(1, n_farmers):
        tok_i, _ = _auth_farmer(c, f"Farmer {i}", f"f{n_farmers}_{i}@example.com")
        pi = c.post(
            "/api/groups/my-parcels",
            headers=_headers(tok_i),
            json={"name": f"Plot {i}", "area_acre": 1.0, "crop_key": "maize", "soil_key": "red_loam", "stage": "development"},
        ).json()
        jr = c.post(f"/api/invitations/{raw_tok}/join", headers=_headers(tok_i), json={"parcel_id": pi["id"]}).json()
        c.post(f"/api/groups/{gid}/requests/{jr['request_id']}/approve", headers=_headers(tok_coord))

    ses = c.post(f"/api/groups/{gid}/sessions/start", headers=_headers(tok_coord))
    assert ses.status_code == 200
    assert len(ses.json()["latest_allocation"]["plan"]["plots"]) == n_farmers


def test_group_scoped_websocket_auth_and_broadcast(client):
    c, _ = client
    tok_a, _ = _auth_farmer(c, "WS Farmer A", "wsa@example.com")
    tok_b, _ = _auth_farmer(c, "WS Farmer B", "wsb@example.com")
    pa = c.post(
        "/api/groups/my-parcels",
        headers=_headers(tok_a),
        json={"name": "WS Plot A", "area_acre": 1.0, "crop_key": "ragi", "soil_key": "red_loam", "stage": "mid"},
    ).json()
    gid = c.post(
        "/api/groups",
        headers=_headers(tok_a),
        json={"name": "WS Group", "parcel_id": pa["id"]},
    ).json()["group"]["id"]

    # Unauthorized Farmer B cannot subscribe to group WS
    with pytest.raises(Exception):
        with c.websocket_connect(f"/ws?group_id={gid}&token={tok_b}"):
            pass

    # Authorized Farmer A connects and receives hello
    with c.websocket_connect(f"/ws?group_id={gid}&token={tok_a}") as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "hello"
        assert hello["payload"]["group_scoped"] is True


def test_real_geometry_soil_profile_delivery_events_and_report(client):
    c, _ = client
    tok_a, _ = _auth_farmer(c, "Real Farmer A", "reala@example.com")
    pa = c.post(
        "/api/groups/my-parcels",
        headers=_headers(tok_a),
        json={"name": "Real Plot A", "area_acre": 2.0, "crop_key": "ragi", "soil_key": "red_loam", "stage": "mid"},
    ).json()
    assert pa["has_geometry"] is False

    # Map geometry for own parcel
    g_res = c.patch(
        f"/api/groups/my-parcels/{pa['id']}/geometry",
        headers=_headers(tok_a),
        json={
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[75.921, 14.464], [75.922, 14.464], [75.922, 14.465], [75.921, 14.465], [75.921, 14.464]]],
            }
        },
    )
    assert g_res.status_code == 200
    assert g_res.json()["has_geometry"] is True

    gid = c.post(
        "/api/groups",
        headers=_headers(tok_a),
        json={"name": "Real Data Group", "parcel_id": pa["id"], "source_lat": 14.4644, "source_lng": 75.9218},
    ).json()["group"]["id"]

    # Soil profile
    sp = c.post(
        f"/api/groups/{gid}/soil-profiles",
        headers=_headers(tok_a),
        json={"parcel_id": pa["id"], "soil_type": "Red Loam", "ph": 6.8, "notes": "Lab sample"},
    )
    assert sp.status_code == 201
    sps = c.get(f"/api/groups/{gid}/soil-profiles", headers=_headers(tok_a)).json()
    assert len(sps["soil_profiles"]) == 1
    assert sps["soil_profiles"][0]["ph"] == 6.8

    # Start sharing & record actual delivery
    ses = c.post(f"/api/groups/{gid}/sessions/start", headers=_headers(tok_a)).json()
    rcpt_id = ses["receipts"][0]["id"]
    deliv = c.post(
        f"/api/groups/{gid}/receipts/{rcpt_id}/delivery",
        headers=_headers(tok_a),
        json={"delivery_type": "measured", "litres": 12500, "note": "Flow meter"},
    )
    assert deliv.status_code == 200
    assert deliv.json()["receipts"][0]["measured_delivered_L"] == 12500

    # Paginated events, notifications, and farm report
    evts = c.get(f"/api/groups/{gid}/events?limit=10&offset=0", headers=_headers(tok_a)).json()
    assert evts["total"] >= 3
    notifs = c.get("/api/groups/my/notifications", headers=_headers(tok_a)).json()
    assert len(notifs["notifications"]) >= 3
    rep = c.get("/api/groups/my/report", headers=_headers(tok_a)).json()
    assert len(rep["parcels"]) == 1
    assert len(rep["soil_profiles"]) == 1
    assert len(rep["allocation_receipts"]) == 1

    # Mrida, Fasal, Ritu, Sahay unified intelligence endpoints
    mrida = c.get(f"/api/agri/mrida/recommendations?parcel_id={pa['id']}", headers=_headers(tok_a))
    assert mrida.status_code == 200
    assert mrida.json()["status"] == "ready"
    assert len(mrida.json()["recommendations"]) >= 1

    fasal = c.get(f"/api/agri/fasal/recommendations?parcel_id={pa['id']}", headers=_headers(tok_a))
    assert fasal.status_code == 200
    assert len(fasal.json()["recommendations"]) >= 4

    crp = c.post(
        "/api/agri/crops",
        headers=_headers(tok_a),
        json={"parcel_id": pa["id"], "crop_key": "ragi", "stage": "mid", "cultivated_area_acre": 1.5},
    )
    assert crp.status_code == 201
    assert len(c.get("/api/agri/crops", headers=_headers(tok_a)).json()["crops"]) == 1

    ritu = c.get("/api/agri/ritu/weather")
    assert ritu.status_code == 200
    assert "et0_today_mm" in ritu.json()

    sahay = c.get("/api/agri/sahay/overview", headers=_headers(tok_a))
    assert sahay.status_code == 200
    assert len(sahay.json()["schemes"]) >= 3
