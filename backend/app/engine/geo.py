"""Pure-Python geospatial helpers for NeerNeeti Land Map (no web/DB imports)."""

import math
from typing import Sequence

from .crops import SQ_M_PER_ACRE

EARTH_RADIUS_M: float = 6371008.8


def _strip_closing(ring: Sequence[Sequence[float]]) -> list[list[float]]:
    pts = [[float(p[0]), float(p[1])] for p in ring]
    if len(pts) >= 2 and pts[0][0] == pts[-1][0] and pts[0][1] == pts[-1][1]:
        pts = pts[:-1]
    return pts


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in metres between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def centroid_lnglat(ring: Sequence[Sequence[float]]) -> tuple[float, float]:
    """Compute [lng, lat] centroid of a polygon ring."""
    pts = _strip_closing(ring)
    if not pts:
        return (0.0, 0.0)
    n = len(pts)
    avg_lng = sum(p[0] for p in pts) / n
    avg_lat = sum(p[1] for p in pts) / n
    return (avg_lng, avg_lat)


def polygon_area_m2(ring_lnglat: Sequence[Sequence[float]]) -> tuple[float, float]:
    """Project ring to local equirectangular plane around centroid and return (m2, acres)."""
    pts = _strip_closing(ring_lnglat)
    if len(pts) < 3:
        return (0.0, 0.0)

    lng0, lat0 = centroid_lnglat(pts)
    cos_lat0 = math.cos(math.radians(lat0))
    xy = [
        (
            EARTH_RADIUS_M * math.radians(p[0] - lng0) * cos_lat0,
            EARTH_RADIUS_M * math.radians(p[1] - lat0),
        )
        for p in pts
    ]

    area2 = 0.0
    n = len(xy)
    for i in range(n):
        x1, y1 = xy[i]
        x2, y2 = xy[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1

    m2 = 0.5 * abs(area2)
    acres = m2 / SQ_M_PER_ACRE
    return (m2, acres)


def _segments_intersect(
    a1: Sequence[float],
    a2: Sequence[float],
    b1: Sequence[float],
    b2: Sequence[float],
) -> bool:
    """Return True if closed segments a1-a2 and b1-b2 intersect."""
    def ccw(p1: Sequence[float], p2: Sequence[float], p3: Sequence[float]) -> float:
        return (p3[1] - p1[1]) * (p2[0] - p1[0]) - (p2[1] - p1[1]) * (p3[0] - p1[0])

    d1 = ccw(b1, b2, a1)
    d2 = ccw(b1, b2, a2)
    d3 = ccw(a1, a2, b1)
    d4 = ccw(a1, a2, b2)

    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
        (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
    ):
        return True

    def on_seg(p: Sequence[float], q: Sequence[float], r: Sequence[float]) -> bool:
        return (
            min(p[0], r[0]) - 1e-12 <= q[0] <= max(p[0], r[0]) + 1e-12
            and min(p[1], r[1]) - 1e-12 <= q[1] <= max(p[1], r[1]) + 1e-12
        )

    if abs(d1) <= 1e-12 and on_seg(b1, a1, b2):
        return True
    if abs(d2) <= 1e-12 and on_seg(b1, a2, b2):
        return True
    if abs(d3) <= 1e-12 and on_seg(a1, b1, a2):
        return True
    if abs(d4) <= 1e-12 and on_seg(a1, b2, a2):
        return True
    return False


def validate_polygon(
    ring: Sequence[Sequence[float]],
) -> tuple[bool, str | None, list[list[float]]]:
    """Validate a GeoJSON-style [lng, lat] ring. Returns (ok, error_msg, closed_ring)."""
    if not isinstance(ring, (list, tuple)) or len(ring) < 3:
        return False, "Polygon must have at least 3 vertices.", []

    pts: list[list[float]] = []
    for idx, pt in enumerate(ring):
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            return False, f"Vertex {idx} must be a [lng, lat] pair.", []
        try:
            lng = float(pt[0])
            lat = float(pt[1])
        except (TypeError, ValueError):
            return False, f"Vertex {idx} contains non-numeric coordinates.", []
        if not (math.isfinite(lng) and math.isfinite(lat)):
            return False, f"Vertex {idx} contains non-finite coordinates.", []
        if not (-180.0 <= lng <= 180.0):
            return False, f"Longitude {lng} at vertex {idx} is outside [-180, 180].", []
        if not (-90.0 <= lat <= 90.0):
            return False, f"Latitude {lat} at vertex {idx} is outside [-90, 90].", []
        pts.append([lng, lat])

    # Check consecutive duplicates before stripping closure
    for i in range(len(pts) - 1):
        if pts[i][0] == pts[i + 1][0] and pts[i][1] == pts[i + 1][1]:
            return False, f"Polygon has repeated consecutive point at vertex {i + 1}.", []

    if pts[0][0] == pts[-1][0] and pts[0][1] == pts[-1][1]:
        open_pts = pts[:-1]
    else:
        open_pts = pts

    distinct = {(p[0], p[1]) for p in open_pts}
    if len(open_pts) < 3 or len(distinct) < 3:
        return False, "Polygon must have at least 3 distinct vertices.", []

    n = len(open_pts)
    for i in range(n):
        a1 = open_pts[i]
        a2 = open_pts[(i + 1) % n]
        for j in range(i + 1, n):
            # Skip adjacent edges (including wrap-around)
            if j == i or j == (i + 1) % n or (j + 1) % n == i:
                continue
            b1 = open_pts[j]
            b2 = open_pts[(j + 1) % n]
            if _segments_intersect(a1, a2, b1, b2):
                return False, "Polygon edges must not self-intersect.", []

    closed = open_pts + [open_pts[0][:]]
    _, acres = polygon_area_m2(closed)
    if acres < 0.05:
        return False, f"Polygon area ({acres:.3f} acres) is below minimum 0.05 acres.", []
    if acres > 20.0:
        return False, f"Polygon area ({acres:.2f} acres) exceeds maximum 20.0 acres.", []

    return True, None, closed


def offsets_to_ring(
    origin_lat: float,
    origin_lng: float,
    east_min_m: float,
    east_max_m: float,
    north_min_m: float,
    north_max_m: float,
) -> list[list[float]]:
    """Build a closed [lng, lat] rectangle ring from metre offsets relative to origin."""
    cos_lat = math.cos(math.radians(origin_lat))

    def to_lnglat(east_m: float, north_m: float) -> list[float]:
        d_lat = math.degrees(north_m / EARTH_RADIUS_M)
        d_lng = math.degrees(east_m / (EARTH_RADIUS_M * cos_lat))
        return [round(origin_lng + d_lng, 7), round(origin_lat + d_lat, 7)]

    sw = to_lnglat(east_min_m, north_min_m)
    se = to_lnglat(east_max_m, north_min_m)
    ne = to_lnglat(east_max_m, north_max_m)
    nw = to_lnglat(east_min_m, north_max_m)
    return [sw, se, ne, nw, sw[:]]


def translate_ring(
    ring: Sequence[Sequence[float]],
    d_lat: float,
    d_lng: float,
) -> list[list[float]]:
    """Shift all vertices of a ring by (d_lat, d_lng)."""
    return [[round(float(p[0]) + d_lng, 7), round(float(p[1]) + d_lat, 7)] for p in ring]
