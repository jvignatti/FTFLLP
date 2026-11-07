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


def _suffix(aim: str) -> str:
    return "zoom" if aim in (None, "map_position") else "zoomaim"


def zoom_manifest_path(corridor: str, aim: str = "map_position"):
    from src.utils.io import DATA_RAW
    return DATA_RAW / "zoom" / f"{corridor}_{_suffix(aim)}_manifest.parquet"


def download(zplan: pd.DataFrame, client, corridor: str, zcfg: dict, aim: str = "map_position") -> tuple[pd.DataFrame, str]:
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
    off = int(zcfg["image_id_offset"][corridor]) + (0 if _suffix(aim) == "zoom" else 2000000)
    man.insert(0, "image_id", range(off + 1, off + len(man) + 1))
    p = zoom_manifest_path(corridor, aim)
    p.parent.mkdir(parents=True, exist_ok=True)
    man.to_parquet(p, index=False)
    h = sha256_file(p)
    register("manifests", f"{corridor}_{_suffix(aim)}", h)
    return man, h


def load_zoom_manifest(corridor: str, aim: str = "map_position") -> tuple[pd.DataFrame, str] | tuple[None, None]:
    from src.utils.hashing import registered, verify
    p = zoom_manifest_path(corridor, aim)
    name = f"{corridor}_{_suffix(aim)}"
    if not p.exists() or registered("manifests", name) is None:
        return None, None
    return pd.read_parquet(p), verify("manifests", name, p)


def plan_by_sighting(assets: pd.DataFrame, obs: pd.DataFrame, manifest: pd.DataFrame, panos: pd.DataFrame,
                     zcfg: dict, camera_height_m: float) -> pd.DataFrame:
    """Re-aimed zoom (OD-019): aim from the pole's pixel azimuth in one of its own sightings.

    Sighting choice: the pole's sighting whose pano is 8-20 m from the pole (closest to 12 m; fallback 5-30 m).
    Heading = azimuth of the pole-box centre in that image (camera model, no map-position error).
    Pitch = elevation of target_height_m at that pano-pole distance. FOV unchanged (30 deg).
    """
    from src.geolocation.camera import pixel_to_ray
    lo, hi = zcfg["range_window_m"]
    flo, fhi = zcfg["fallback_range_m"]
    w, h = zcfg["size_px"]
    man = manifest.set_index("image_id")
    pxy = panos.set_index("pano_id")[["x", "y", "capture_date"]]
    ob = obs.set_index("obs_id")
    rows = []
    for a in assets.itertuples():
        mem = ob.loc[[m for m in a.member_obs if m in ob.index]]
        if mem.empty:
            continue
        cand = []
        for r in mem.itertuples():
            im = man.loc[int(r.image_id)]
            p = pxy.loc[im.pano_id]
            d = float(np.hypot(p.x - a.x, p.y - a.y))
            cand.append((d, r, im, p))
        win = [c for c in cand if lo <= c[0] <= hi] or [c for c in cand if flo <= c[0] <= fhi]
        if not win:
            continue
        d, r, im, p = min(win, key=lambda c: (abs(c[0] - zcfg["preferred_range_m"]), -c[1].pole_score))
        az, _ = pixel_to_ray((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, int(im.width_px), int(im.height_px),
                             float(im.fov_deg), float(im.pitch_deg), float(im.heading_deg))
        pitch = round(math.degrees(math.atan2(zcfg["target_height_m"] - camera_height_m, d)), 2)
        key = ImageKey(im.pano_id, round(az, 3), pitch, float(zcfg["fov_deg"]), w, h)
        rows.append({"asset_key": int(a.asset_key), "target_x": float(a.x), "target_y": float(a.y),
                     "pano_id": im.pano_id, "distance_m": round(d, 1), "heading_deg": round(az, 3),
                     "pitch_deg": pitch, "fov_deg": float(zcfg["fov_deg"]), "capture_date": p.capture_date,
                     "aim_from_image_id": int(r.image_id), "key": key})
    return pd.DataFrame(rows)
