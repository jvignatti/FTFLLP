"""GMP verifier (OD-010, decided by JC 2026-11-04).

- agreement():  diagnostics only; how predicted assets line up with GMP poles.
- snap():       the verifier step. Every asset whose nearest GMP pole is within snap_radius_m is
                dragged onto that pole; several assets on one pole merge (luminaire evidence = any).
                Assets with no GMP pole nearby stay where they are: "challenge" when seen from
                >= challenge_min_panos panos (a pole GMP may lack, e.g. a city light standard),
                otherwise "unverified". A GMP pole whose merged sightings sit, on average, more than
                challenge_offset_m away is flagged "gmp_position_challenged" (kept at GMP position).
- calibrate_height(): camera height implied by sightings of snapped poles (ranges from GMP).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from src.utils.matching import hungarian_match


def agreement(assets: pd.DataFrame, gmp: pd.DataFrame, radius_m: float = 10.0) -> dict:
    pairs, ua, ug = hungarian_match(assets[["x", "y"]].to_numpy(), gmp[["x", "y"]].to_numpy(), radius_m)
    d = np.array([p[2] for p in pairs])
    near = cKDTree(gmp[["x", "y"]].to_numpy()).query(assets[["x", "y"]].to_numpy())[0] if len(assets) else np.array([])
    return {
        "assets": len(assets), "gmp_poles": len(gmp), "radius_m": radius_m,
        "gmp_poles_matched": len(pairs), "gmp_coverage": round(len(pairs) / len(gmp), 3) if len(gmp) else None,
        "assets_matched": len(pairs), "assets_unmatched": len(ua),
        "assets_per_gmp_pole": round(len(assets) / len(gmp), 2) if len(gmp) else None,
        "match_dist_median_m": round(float(np.median(d)), 2) if len(d) else None,
        "match_dist_p90_m": round(float(np.percentile(d, 90)), 2) if len(d) else None,
        "nearest_gmp_median_m": round(float(np.median(near)), 2) if len(near) else None,
        "assets_beyond_15m_of_any_gmp": int((near > 15).sum()),
    }


def snap(assets: pd.DataFrame, gmp: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    r, min_panos, ch_off = cfg["snap_radius_m"], cfg["challenge_min_panos"], cfg["challenge_offset_m"]
    a = assets.copy()
    dist, idx = cKDTree(gmp[["x", "y"]].to_numpy()).query(a[["x", "y"]].to_numpy())
    a["gmp_idx"] = np.where(dist <= r, idx, -1)
    rows = []
    for gi, g in a[a.gmp_idx >= 0].groupby("gmp_idx"):
        p = gmp.iloc[int(gi)]
        off = float(np.hypot(np.average(g.x, weights=g.n_observations) - p.x,
                             np.average(g.y, weights=g.n_observations) - p.y))
        panos = int(g.n_panos.sum())
        rows.append({
            "asset_key": int(g.asset_key.min()), "x": float(p.x), "y": float(p.y),
            "has_luminaire": bool(g.has_luminaire.any()), "luminaire_count": 1,
            "n_lit_sightings": int(g.n_lit_sightings.sum()) if "n_lit_sightings" in g else None,
            "luminaire_score": float(g.luminaire_score.max()), "pole_score": float(g.pole_score.max()),
            "n_observations": int(g.n_observations.sum()), "n_panos": panos,
            "n_triangulated": int(g.n_triangulated.sum()),
            "capture_date_min": g.capture_date_min.min(), "capture_date_max": g.capture_date_max.max(),
            "best_image_id": int(g.loc[g.pole_score.idxmax(), "best_image_id"]),
            "member_obs": [m for ms in g.member_obs for m in ms],
            "position_source": "gmp_snap", "gmp_id": int(p.gmp_id), "merged_assets": len(g),
            "detection_offset_m": round(off, 2),
            "gmp_status": "gmp_position_challenged" if (off > ch_off and panos >= min_panos) else "verified",
        })
    free = a[a.gmp_idx < 0].copy()
    free["position_source"] = "detection"
    free["gmp_id"] = -1
    free["merged_assets"] = 1
    free["detection_offset_m"] = np.nan
    free["gmp_status"] = np.where(free.n_panos >= min_panos, "challenge", "unverified")
    out = pd.concat([pd.DataFrame(rows), free.drop(columns=["gmp_idx"])], ignore_index=True)
    return out


def calibrate_height(obs: pd.DataFrame, snapped: pd.DataFrame, min_r: float = 4.0, max_r: float = 25.0) -> dict:
    """Camera height implied by ground-plane sightings of GMP-verified poles: h = r_true * tan(-elev)."""
    ver = snapped[snapped.position_source == "gmp_snap"]
    pos = {m: (row.x, row.y) for row in ver.itertuples() for m in row.member_obs}
    o = obs[obs.obs_id.isin(pos) & (obs.base_elevation_deg < 0)]
    if o.empty:
        return {"n": 0}
    gx = np.array([pos[m][0] for m in o.obs_id]); gy = np.array([pos[m][1] for m in o.obs_id])
    r_true = np.hypot(gx - o.cam_x.to_numpy(), gy - o.cam_y.to_numpy())
    keep = (r_true >= min_r) & (r_true <= max_r)
    h = r_true[keep] * np.tan(np.radians(-o.base_elevation_deg.to_numpy()[keep]))
    return {"n": int(keep.sum()), "height_median_m": round(float(np.median(h)), 2),
            "height_iqr_m": [round(float(np.percentile(h, 25)), 2), round(float(np.percentile(h, 75)), 2)],
            "range_window_m": [min_r, max_r]}


__all__ = ["agreement", "snap", "calibrate_height", "math"]
