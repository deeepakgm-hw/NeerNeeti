
import pytest
from app.engine.soil_photo import extract_features, quality_check
from PIL import Image, ImageDraw, ImageFilter
import io
import numpy as np

def create_test_image(color, blur=False, noise=True):
    img = Image.new('RGB', (200, 200), color=color)
    if noise:
        # Add some random noise so laplacian variance > 1.0
        arr = np.array(img)
        noise_arr = np.random.randint(-10, 10, arr.shape, dtype=int)
        arr = np.clip(arr.astype(int) + noise_arr, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(5))
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()

def test_features():
    img_dark = create_test_image((50, 25, 10))
    img_light = create_test_image((150, 75, 30))

    f_dark = extract_features(img_dark)
    f_light = extract_features(img_light)
    assert f_dark["mean_l"] < f_light["mean_l"]

def test_quality():
    good = create_test_image((100, 50, 20))
    q1 = quality_check(good)
    assert q1["ok"] is True

    blur = create_test_image((100, 50, 20), blur=True)
    q2 = quality_check(blur)
    assert q2["ok"] is False

    green = create_test_image((0, 200, 0))
    q3 = quality_check(green)
    assert q3["ok"] is False

def test_calibration_logic():
    from app.engine.soil_photo import wetness_from_features

    dry_anchor = {"mean_l": 100.0}
    wet_anchor = {"mean_l": 50.0} # Wet soil is darker (lower L)

    # 1. Exact matches
    res_dry = wetness_from_features({"mean_l": 100.0}, dry_anchor, wet_anchor)
    assert res_dry["calibrated"] is True
    assert res_dry["wetness"] == 0.0

    res_wet = wetness_from_features({"mean_l": 50.0}, dry_anchor, wet_anchor)
    assert res_wet["wetness"] == 1.0

    # 2. Midpoint
    res_mid = wetness_from_features({"mean_l": 75.0}, dry_anchor, wet_anchor)
    assert res_mid["wetness"] == 0.5

    # 3. Clipping
    res_over = wetness_from_features({"mean_l": 120.0}, dry_anchor, wet_anchor)
    assert res_over["wetness"] == 0.0
    res_under = wetness_from_features({"mean_l": 30.0}, dry_anchor, wet_anchor)
    assert res_under["wetness"] == 1.0

    # 4. Reject near-identical anchors
    bad_wet = {"mean_l": 98.0}
    res_bad = wetness_from_features({"mean_l": 99.0}, dry_anchor, bad_wet)
    assert res_bad["calibrated"] is False
    assert "too similar" in res_bad["message_en"]
