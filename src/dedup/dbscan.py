"""DBSCAN consolidation of observations into one asset per pole (EPSG:32145)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN


def consolidate(obs: pd.DataFrame, dedup_cfg: dict, luminaire_threshold: float) -> pd.DataFrame:
    """obs needs x, y, method, pole_score, luminaire_score, pano_id, image_id, capture_date.

    Observations without a location (method == 'none') are dropped here.
    """
    if dedup_cfg["algorithm"] != "dbscan":
        raise NotImplementedError(dedup_cfg["algorithm"])
    o = obs[obs.method != "none"].dropna(subset=["x", "y"]).reset_index(drop=True)
    cols = ["asset_key", "x", "y", "has_luminaire", "luminaire_count", "n_lit_sightings", "luminaire_score",
            "pole_score", "n_observations", "n_panos", "n_triangulated", "capture_date_min",
            "capture_date_max", "best_image_id", "member_obs"]
    if o.empty:
        return pd.DataFrame(columns=cols)
    labels = DBSCAN(eps=dedup_cfg["eps_m"], min_samples=dedup_cfg["min_samples"]).fit_predict(o[["x", "y"]])
    o["cluster"] = labels
    tri_w = float(dedup_cfg["triangulated_weight"])
    rows = []
    for k, g in o[o.cluster >= 0].groupby("cluster", sort=True):
        w = g.pole_score.to_numpy() * np.where(g.method == "triangulation", tri_w, 1.0)
        if dedup_cfg["location"] != "score_weighted_mean":
            raise NotImplementedError(dedup_cfg["location"])
        lum = g.luminaire_score.max()
        rule = dedup_cfg["has_luminaire_rule"]
        n_lit = int((g.luminaire_score >= luminaire_threshold).sum())
        if rule == "any_member_above_threshold":
            has = n_lit >= 1
        elif rule == "consensus_2":
            # Cautious multi-view consensus: a pole seen in >= 2 sightings needs >= 2 lit sightings;
            # a pole seen only once keeps the single-sighting call (otherwise it could never be lit).
            has = n_lit >= 2 if len(g) >= 2 else n_lit == 1
        else:
            raise NotImplementedError(rule)
        dates = g.capture_date.dropna().astype(str)
        rows.append({
            "asset_key": int(k),
            "x": float(np.average(g.x, weights=w)), "y": float(np.average(g.y, weights=w)),
            "has_luminaire": bool(has), "luminaire_count": 1, "n_lit_sightings": n_lit,
            "luminaire_score": float(lum), "pole_score": float(g.pole_score.max()),
            "n_observations": len(g), "n_panos": g.pano_id.nunique(),
            "n_triangulated": int((g.method == "triangulation").sum()),
            "capture_date_min": dates.min() if len(dates) else None,
            "capture_date_max": dates.max() if len(dates) else None,
            "best_image_id": int(g.loc[g.pole_score.idxmax(), "image_id"]),
            "member_obs": g.obs_id.tolist() if "obs_id" in g else [],
        })
    return pd.DataFrame(rows, columns=cols)
