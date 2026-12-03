
import pytest
from fastapi.testclient import TestClient
from app.main import app
import json
import io
import numpy as np
from PIL import Image

client = TestClient(app)

def create_test_image(color=(100, 50, 20)):
    img = Image.new('RGB', (200, 200), color=color)
    arr = np.array(img)
    noise_arr = np.random.randint(-10, 10, arr.shape, dtype=int)
    arr = np.clip(arr.astype(int) + noise_arr, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)
    buf = io.BytesIO()
    img.save(buf, format='JPEG')
    return buf.getvalue()

def test_soil_photo_api():
    # 1. Calibrate (Dry)
    img_dry = create_test_image((200, 150, 100)) # Light
    response = client.post(
        "/api/soil-photo/calibrate",
        data={"plot_id": "A", "kind": "dry"},
        files={"image": ("dry.jpg", img_dry, "image/jpeg")}
    )
    assert response.status_code == 200

    # 2. Calibrate (Wet)
    img_wet = create_test_image((50, 30, 20)) # Dark
    response = client.post(
        "/api/soil-photo/calibrate",
        data={"plot_id": "A", "kind": "wet"},
        files={"image": ("wet.jpg", img_wet, "image/jpeg")}
    )
    assert response.status_code == 200
    assert response.json()["calibrated"] is True

    # 3. Analyze
    img_test = create_test_image((100, 80, 50))
    response = client.post(
        "/api/soil-photo/analyze",
        data={"plot_id": "A"},
        files={"image": ("test.jpg", img_test, "image/jpeg")}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["calibrated"] is True
    assert "photo_id" in data

    # 4. Confirm
    response = client.post(
        "/api/soil-photo/confirm",
        data={"photo_id": data["photo_id"], "confirmed_class": "loose_ball"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

    # 5. Reset
    response = client.post("/api/reset")
    assert response.status_code == 200

    # Verify reset
    response = client.get("/api/soil-photo/plots/A/status")
    assert response.json()["calibrated"] is False
