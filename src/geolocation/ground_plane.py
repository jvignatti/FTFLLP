"""Single-view ground-plane range (baseline)."""
from __future__ import annotations

import math

from src.utils.geo import unit_from_bearing


def ground_range(elevation_deg: float, camera_height_m: float, min_depression_deg: float,
                 max_range_m: float) -> float | None:
    """Horizontal range to the ground point seen at elevation_deg, or None if invalid."""
    if elevation_deg >= -min_depression_deg:
        return None
    r = camera_height_m / math.tan(math.radians(-elevation_deg))
    return r if r <= max_range_m else None


def locate(cam_xy: tuple[float, float], azimuth_deg: float, range_m: float) -> tuple[float, float]:
    d = unit_from_bearing(azimuth_deg) * range_m
    return cam_xy[0] + d[0], cam_xy[1] + d[1]
