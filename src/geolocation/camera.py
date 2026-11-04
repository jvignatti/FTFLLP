"""Pinhole camera, no roll, pitch as a rotation (01_project_design.md §3.5).

Do not replace with elevation = pitch + atan((H/2 - v)/f): exact only on the
centre column.
"""
from __future__ import annotations

import math


def focal_px(width: int, fov_deg: float) -> float:
    return (width / 2.0) / math.tan(math.radians(fov_deg) / 2.0)


def pixel_to_ray(u: float, v: float, width: int, height: int, fov_deg: float,
                 pitch_deg: float, heading_deg: float) -> tuple[float, float]:
    """Return (azimuth_deg compass, elevation_deg) of the ray through pixel (u, v)."""
    f = focal_px(width, fov_deg)
    x = u - width / 2.0
    y = height / 2.0 - v
    z = f
    th = math.radians(pitch_deg)
    up = y * math.cos(th) + z * math.sin(th)
    fwd = z * math.cos(th) - y * math.sin(th)
    right = x
    az = (heading_deg + math.degrees(math.atan2(right, fwd))) % 360.0
    el = math.degrees(math.atan2(up, math.hypot(right, fwd)))
    return az, el
