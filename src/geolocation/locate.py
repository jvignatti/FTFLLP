"""Turn pole detections into geolocated observations according to config/geolocation.yaml."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.geolocation.camera import pixel_to_ray
from src.geolocation.ground_plane import ground_range, locate
from src.geolocation.triangulation import triangulate


def geolocate(poles: pd.DataFrame, manifest: pd.DataFrame, panos: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """poles: one row per pole detection with image_id, pole_score, luminaire_score, base_u, base_v.

    Returns observations with x, y (EPSG:32145), method, range_m, azimuth_deg.
    """
    gp_cfg, cam = cfg["ground_plane"], cfg["camera"]
    m = poles.merge(manifest[["image_id", "pano_id", "heading_deg", "pitch_deg", "fov_deg",
                              "width_px", "height_px", "capture_date"]], on="image_id")
    m = m.merge(panos[["pano_id", "x", "y"]].rename(columns={"x": "cam_x", "y": "cam_y"}), on="pano_id")
    az, el, rng, gx, gy = [], [], [], [], []
    for r in m.itertuples():
        a, e = pixel_to_ray(r.base_u, r.base_v, r.width_px, r.height_px, r.fov_deg, r.pitch_deg, r.heading_deg)
        rg = ground_range(e, cam["height_m"], gp_cfg["min_depression_deg"], gp_cfg["max_range_m"])
        az.append(a); el.append(e); rng.append(rg if rg is not None else np.nan)
        if rg is None:
            gx.append(np.nan); gy.append(np.nan)
        else:
            px, py = locate((r.cam_x, r.cam_y), a, rg)
            gx.append(px); gy.append(py)
    m["azimuth_deg"], m["base_elevation_deg"], m["range_m"] = az, el, rng
    m["gp_x"], m["gp_y"] = gx, gy

    method = cfg["method"]
    if method == "ground_plane":
        m["x"], m["y"] = m.gp_x, m.gp_y
        m["method"] = np.where(m.gp_x.isna(), "none", "ground_plane")
        m["n_rays"] = 1
    elif method == "triangulation":
        m = triangulate(m, cfg, max_range_m=gp_cfg["max_range_m"])
    else:
        raise NotImplementedError(f"geolocation method {method} (depth is Phase 2)")
    return m
