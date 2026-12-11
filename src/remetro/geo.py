"""Geodesy helpers.

All metric computations use a conformal projected CRS with small scale error over the
study area (UTM).  v1 computed distances, buffers, KDE bandwidths and catchments in
Web Mercator (EPSG:3857), whose scale factor at latitude φ is sec φ ≈ 1.29 in DC: every
"500 m" catchment was really ≈ 390 m and every reported distance was inflated ≈ 29 %.
"""

from __future__ import annotations

import math

import numpy as np
from pyproj import CRS, Transformer

WGS84 = "EPSG:4326"
EARTH_RADIUS_M = 6_371_008.8


def utm_crs_for(lon: float, lat: float) -> str:
    """NAD83/WGS84 UTM zone CRS for a point (northern hemisphere uses NAD83 UTM in North America)."""
    zone = int((lon + 180) // 6) + 1
    if lat >= 0 and -168 <= lon <= -52 and 10 <= zone <= 23:
        return f"EPSG:{26900 + zone}"  # NAD83 / UTM zone N
    return f"EPSG:{(32600 if lat >= 0 else 32700) + zone}"


def transformer(src: str, dst: str) -> Transformer:
    return Transformer.from_crs(CRS.from_user_input(src), CRS.from_user_input(dst), always_xy=True)


def haversine_m(lon1, lat1, lon2, lat2) -> np.ndarray:
    """Vectorised great-circle distance in metres."""
    lon1, lat1, lon2, lat2 = map(np.radians, (lon1, lat1, lon2, lat2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def mercator_scale_factor(lat_deg: float) -> float:
    """Linear scale factor of spherical Web Mercator at a latitude (used in the audit)."""
    return 1.0 / math.cos(math.radians(lat_deg))


def turn_angle_deg(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """Interior angle ∠abc in degrees (180 = straight through b)."""
    v1 = a - b
    v2 = c - b
    n = np.linalg.norm(v1) * np.linalg.norm(v2)
    if n == 0:
        return 180.0
    cosang = float(np.clip(np.dot(v1, v2) / n, -1.0, 1.0))
    return math.degrees(math.acos(cosang))
