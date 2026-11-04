"""CRS transforms and planar bearing helpers. All distance math in EPSG:32145."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from pyproj import Transformer

GEO = "EPSG:4326"
METRIC = "EPSG:32145"


@lru_cache(maxsize=4)
def _tf(src: str, dst: str) -> Transformer:
    return Transformer.from_crs(src, dst, always_xy=True)


def to_metric(lon, lat, metric: str = METRIC):
    return _tf(GEO, metric).transform(lon, lat)


def to_geo(x, y, metric: str = METRIC):
    return _tf(metric, GEO).transform(x, y)


def bearing_deg(dx: float, dy: float) -> float:
    """Compass bearing (0 = north/+y, 90 = east/+x) of a planar vector."""
    return math.degrees(math.atan2(dx, dy)) % 360.0


def unit_from_bearing(bearing: float) -> np.ndarray:
    b = math.radians(bearing)
    return np.array([math.sin(b), math.cos(b)])


def wrap180(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0
