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
        rows.append({"asset_key": int(a.asset_key), "target_x": float(a.x), "target_y": float(a.y),
                     "pano_id": pn.pano_id, "distance_m": round(float(d[k]), 1),
                     "heading_deg": heading, "pitch_deg": pitch, "fov_deg": float(zcfg["fov_deg"]),
                     "capture_date": pn.capture_date, "key": key})
    return pd.DataFrame(rows)


def zoom_manifest_path(corridor: str):
    from src.utils.io import DATA_RAW
    return DATA_RAW / "zoom" / f"{corridor}_zoom_manifest.parquet"


def download(zplan: pd.DataFrame, client, corridor: str, zcfg: dict) -> tuple[pd.DataFrame, str]:
    """Fetch planned zoom images (cache by key; never re-request) and write + register the zoom manifest."""
    from src.utils.hashing import register, sha256_file
    from src.utils.io import DATA_RAW
    rows = []
    for r in zplan.itertuples():
        path, digest, ts = client.fetch_image(r.key)
        rows.append({"target_x": r.target_x, "target_y": r.target_y, "pano_id": r.pano_id, "distance_m": r.distance_m,
                     "heading_deg": r.heading_deg, "pitch_deg": r.pitch_deg, "fov_deg": r.fov_deg,
                     "width_px": r.key.width, "height_px": r.key.height, "capture_date": r.capture_date,
                     "request_ts": ts or "cached", "file_sha256": digest, "local_path": str(path.relative_to(DATA_RAW))})
    man = pd.DataFrame(rows).drop_duplicates("local_path").reset_index(drop=True)
    off = int(zcfg["image_id_offset"][corridor])
    man.insert(0, "image_id", range(off + 1, off + len(man) + 1))
    p = zoom_manifest_path(corridor)
    p.parent.mkdir(parents=True, exist_ok=True)
    man.to_parquet(p, index=False)
    h = sha256_file(p)
    register("manifests", f"{corridor}_zoom", h)
    return man, h


def load_zoom_manifest(corridor: str) -> tuple[pd.DataFrame, str] | tuple[None, None]:
    from src.utils.hashing import registered, verify
    p = zoom_manifest_path(corridor)
    if not p.exists() or registered("manifests", f"{corridor}_zoom") is None:
        return None, None
    return pd.read_parquet(p), verify("manifests", f"{corridor}_zoom", p)
