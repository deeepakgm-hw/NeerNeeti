"""Unit tests for pure-Python geospatial helpers in geo.py."""

import pytest

from app.engine.geo import (
    centroid_lnglat,
    haversine_m,
    offsets_to_ring,
    polygon_area_m2,
    translate_ring,
    validate_polygon,
)


def test_100m_square_area_and_centroid() -> None:
    ring = offsets_to_ring(14.46, 75.92, 0.0, 100.0, 0.0, 100.0)
    m2, acres = polygon_area_m2(ring)
    assert abs(m2 - 10_000.0) / 10_000.0 < 0.01
    assert abs(acres - 2.471) / 2.471 < 0.01

    cx, cy = centroid_lnglat(ring)
    expected_cx = 0.5 * (ring[0][0] + ring[1][0])
    expected_cy = 0.5 * (ring[0][1] + ring[2][1])
    assert abs(cx - expected_cx) < 1e-7
    assert abs(cy - expected_cy) < 1e-7


def test_haversine_0_001_deg_lat() -> None:
    d = haversine_m(14.4644, 75.9218, 14.4654, 75.9218)
    assert abs(d - 111.2) / 111.2 < 0.01


def test_translate_ring_preserves_area() -> None:
    ring = offsets_to_ring(14.4644, 75.9218, 20.0, 83.6, 40.0, 103.6)
    _, a1 = polygon_area_m2(ring)
    shifted = translate_ring(ring, 0.05, -0.04)
    _, a2 = polygon_area_m2(shifted)
    assert abs(a2 - a1) / a1 < 0.005


def test_validate_polygon_rejections() -> None:
    # Fewer than 3 vertices
    ok, msg, _ = validate_polygon([[75.9, 14.4], [75.91, 14.4]])
    assert not ok and msg and "3 vertices" in msg

    # Out-of-bounds latitude
    ok, msg, _ = validate_polygon([[75.9, 95.0], [75.91, 14.4], [75.91, 14.41]])
    assert not ok and msg and "Latitude" in msg

    # Out-of-bounds longitude
    ok, msg, _ = validate_polygon([[190.0, 14.4], [75.91, 14.4], [75.91, 14.41]])
    assert not ok and msg and "Longitude" in msg

    # Repeated consecutive point
    ok, msg, _ = validate_polygon([[75.9, 14.4], [75.9, 14.4], [75.91, 14.4], [75.91, 14.41]])
    assert not ok and msg and "repeated consecutive" in msg

    # Self-intersecting bowtie
    ok, msg, _ = validate_polygon([
        [75.920, 14.460],
        [75.922, 14.462],
        [75.922, 14.460],
        [75.920, 14.462],
    ])
    assert not ok and msg and "self-intersect" in msg

    # Too small (< 0.05 acres = ~202 m2; 5m x 5m = 25 m2)
    tiny = offsets_to_ring(14.4644, 75.9218, 0.0, 5.0, 0.0, 5.0)
    ok, msg, _ = validate_polygon(tiny)
    assert not ok and msg and "0.05 acres" in msg

    # Too large (> 20 acres; 400m x 400m = 160,000 m2 ~ 39.5 acres)
    huge = offsets_to_ring(14.4644, 75.9218, 0.0, 400.0, 0.0, 400.0)
    ok, msg, _ = validate_polygon(huge)
    assert not ok and msg and "20.0 acres" in msg

    # Valid unclosed ring auto-closes
    valid = offsets_to_ring(14.4644, 75.9218, 0.0, 63.6, 0.0, 63.6)[:-1]
    ok, msg, closed = validate_polygon(valid)
    assert ok and msg is None and closed[0] == closed[-1]
