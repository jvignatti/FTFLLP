"""FN review pack for JC (02_evaluation_protocol.md §5). The agent writes it and never opens it.

Per FN gt_id: nearest pano ID, distance, capture date, and crops from already
cached images aimed at the point (no new API calls). No coordinates in the pack.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

from src.geolocation.camera import focal_px
from src.utils.geo import bearing_deg, wrap180
from src.utils.io import DATA_PROCESSED, DATA_RAW


def _project(rel_az_deg, rng, dz, W, H, fov, pitch):
    f = focal_px(W, fov)
    a, th = math.radians(rel_az_deg), math.radians(pitch)
    right, fwd, up = rng * math.sin(a), rng * math.cos(a), dz
    z = fwd * math.cos(th) + up * math.sin(th)
    y = up * math.cos(th) - fwd * math.sin(th)
    if z <= 0:
        return None
    return W / 2 + f * right / z, H / 2 - f * y / z


def write_pack(iter_id: str, fn_gt: pd.DataFrame, panos: pd.DataFrame, manifest: pd.DataFrame,
               camera_height_m: float, n_panos: int = 2) -> int:
    out = DATA_PROCESSED / "fn_review" / iter_id
    out.mkdir(parents=True, exist_ok=True)
    P = panos[["x", "y"]].to_numpy()
    idx = []
    for r in fn_gt.itertuples():
        d = np.hypot(P[:, 0] - r.x, P[:, 1] - r.y)
        for rank, k in enumerate(np.argsort(d)[:n_panos]):
            pano = panos.iloc[k]
            az = bearing_deg(r.x - pano.x, r.y - pano.y)
            imgs = manifest[manifest.pano_id == pano.pano_id]
            if imgs.empty:
                continue
            best = imgs.iloc[int(np.argmin([abs(wrap180(az - h)) for h in imgs.heading_deg]))]
            rel = wrap180(az - best.heading_deg)
            in_frame = abs(rel) < best.fov_deg / 2
            fname = f"{r.gt_id}_rank{rank}.jpg"
            if in_frame:
                im = Image.open(DATA_RAW / best.local_path).convert("RGB")
                W, H = im.size
                base = _project(rel, d[k], -camera_height_m, W, H, best.fov_deg, best.pitch_deg)
                top = _project(rel, d[k], 9.0 - camera_height_m, W, H, best.fov_deg, best.pitch_deg)
                dr = ImageDraw.Draw(im)
                if base and top:
                    dr.line([top, base], fill=(255, 0, 255), width=2)
                    u = base[0]
                    im = im.crop((max(0, int(u) - 160), 0, min(W, int(u) + 160), H))
                im.save(out / fname, quality=92)
            idx.append({"gt_id": r.gt_id, "rank": rank, "pano_id": pano.pano_id,
                        "pano_distance_m": round(float(d[k]), 1), "capture_date": pano.capture_date,
                        "image_id": int(best.image_id), "in_frame": bool(in_frame),
                        "file": fname if in_frame else None, "fn_cause": "", "note": ""})
    pd.DataFrame(idx).to_csv(out / "index.csv", index=False)
    (out / "README.txt").write_text(
        "FN review pack — for JC only. Fill fn_cause per gt_id with one of: no_imagery, date_mismatch, "
        "occluded, too_far, missed_pole, missed_luminaire, mislocated, other. Magenta line = expected pole "
        "position (base to ~9 m) from the nearest panos. No coordinates are stored here.\n", encoding="utf-8")
    return len(fn_gt)
