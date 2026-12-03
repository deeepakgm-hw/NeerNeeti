"""Tests for Bhoomi Land Intelligence (extraction, validation, GIS, human verification, HMAC & audit)."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_bhoomi.db"
    monkeypatch.setenv("NEERNEETI_DB_PATH", str(db_file))
    with TestClient(app) as c:
        yield c


def test_bhoomi_upload_extract_verify_and_gis(client: TestClient):
    sample_doc = (
        "Record of Rights (Pahani / RTC)\n"
        "Survey No: 142/3A\n"
        "Khata Number: 512\n"
        "Owner Name: Ramesh Gowda\n"
        "Plot Area: 2.50 acre\n"
        "Village: Rampur\n"
        "District: Davangere\n"
    ).encode("utf-8")

    up = client.post(
        "/api/bhoomi/upload",
        data={"language": "en", "plot_id": "A"},
        files={"document": ("rtc_142_3A.txt", sample_doc, "text/plain")},
    )
    assert up.status_code == 200
    data = up.json()
    assert data["status"] == "PENDING_REVIEW"
    assert data["fields"]["survey_number"] == "142/3A"
    assert data["fields"]["khata_number"] == "512"

    rec_id = data["id"]

    # Human verification generates HMAC token + audit hash
    ver = client.post(
        f"/api/bhoomi/records/{rec_id}/verify",
        json={"decision": "VERIFIED", "fields": {**data["fields"], "owner_name": "Ramesh Gowda"}},
    )
    assert ver.status_code == 200
    token = ver.json()["verification_token"]
    assert token and len(token) == 20

    # Verify QR / HMAC token and SHA-256 audit chain
    chk = client.get(f"/api/bhoomi/verify/{rec_id}", params={"token": token})
    assert chk.status_code == 200
    assert chk.json()["token_valid"] is True
    assert chk.json()["audit_chain_valid"] is True

    # Invalid token fails verification
    bad = client.get(f"/api/bhoomi/verify/{rec_id}", params={"token": "00000000000000000000"})
    assert bad.status_code == 200
    assert bad.json()["token_valid"] is False

    # Seeded GIS parcel lookup
    gis = client.get("/api/bhoomi/gis/145/2")
    assert gis.status_code == 200
    assert gis.json()["survey_number"] == "145/2"
    assert gis.json()["geometry"]["type"] == "Polygon"
