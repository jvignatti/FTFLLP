"""Plan one pole-top zoom request per predicted pole (config sampling.zoom). Planning only; no API calls.

Aim: heading = bearing pano -> pole; pitch = elevation of target_height_m above the camera at that distance;
FOV 30°. The pano is chosen by distance window (closest to preferred_range_m).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src.imagery.gsv import ImageKey
from src.utils.geo import bearing_deg


def plan(assets: pd.DataFrame, panos: pd.DataFrame, zcfg: dict, camera_height_m: float) -> pd.DataFrame:
    P = panos[["x", "y"]].to_numpy()
    lo, hi = zcfg["range_window_m"]
    flo, fhi = zcfg["fallback_range_m"]
    w, h = zcfg["size_px"]
    rows = []
    for a in assets.itertuples():
        d = np.hypot(P[:, 0] - a.x, P[:, 1] - a.y)
        win = np.flatnonzero((d >= lo) & (d <= hi))
        if not len(win):
            win = np.flatnonzero((d >= flo) & (d <= fhi))
            if not len(win):
                continue
        k = int(win[np.argmin(np.abs(d[win] - zcfg["preferred_range_m"]))])
        pn = panos.iloc[k]
        heading = round(bearing_deg(a.x - pn.x, a.y - pn.y), 3)
        pitch = round(math.degrees(math.atan2(zcfg["target_height_m"] - camera_height_m, d[k])), 2)
        key = ImageKey(pn.pano_id, heading, pitch, float(zcfg["fov_deg"]), w, h)
        rows.append({"asset_key": int(a.asset_key), "pano_id": pn.pano_id, "distance_m": round(float(d[k]), 1),
                     "heading_deg": heading, "pitch_deg": pitch, "fov_deg": float(zcfg["fov_deg"]),
                     "capture_date": pn.capture_date, "key": key})
    return pd.DataFrame(rows)
