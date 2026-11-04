"""Split-level metrics. Outputs contain metrics, IDs and distances only — never GT coordinates."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from shapely import points as shp_points

from src.evaluation.matching import hungarian_match, prf


def _within_corridor(df: pd.DataFrame, line, buffer_m: float) -> pd.DataFrame:
    if df.empty:
        return df
    d = line.distance(shp_points(df[["x", "y"]].to_numpy()))
    return df[np.asarray(d) <= buffer_m]


def _away_from(df: pd.DataFrame, ref: pd.DataFrame | None, r: float) -> pd.DataFrame:
    if ref is None or ref.empty or df.empty:
        return df
    D = cdist(df[["x", "y"]].to_numpy(), ref[["x", "y"]].to_numpy())
    return df[D.min(1) > r]


def _loc(d: list[float]) -> dict:
    if not d:
        return {"median_m": None, "p90_m": None, "max_m": None, "n": 0}
    a = np.asarray(d)
    return {"median_m": float(np.median(a)), "p90_m": float(np.percentile(a, 90)), "max_m": float(a.max()), "n": len(a)}


def evaluate_split(split: str, assets: pd.DataFrame, gt: pd.DataFrame, line, cfg: dict,
                   eps_m: float, dev_gt: pd.DataFrame | None = None) -> tuple[dict, pd.DataFrame]:
    """assets: asset_key, x, y, has_luminaire. gt: gt_id, x, y, has_luminaire, source."""
    m = cfg["matching"]
    R = m["match_radius_m"]
    A = _within_corridor(assets, line, m["corridor_buffer_m"])
    G = _within_corridor(gt, line, m["corridor_buffer_m"])
    if split == "VAL" and m["exclude_dev_from_val"]:
        A, G = _away_from(A, dev_gt, R), _away_from(G, dev_gt, R)

    AL, GL = A[A.has_luminaire].reset_index(drop=True), G[G.has_luminaire].reset_index(drop=True)
    pairs, up, ug = hungarian_match(AL[["x", "y"]].to_numpy(), GL[["x", "y"]].to_numpy(), R)
    lum = prf(len(pairs), len(up), len(ug))

    rows = [{"split": split, "stage": "luminaire", "gt_id": GL.gt_id[g], "asset_key": int(AL.asset_key[p]),
             "distance_m": d, "outcome": "TP"} for p, g, d in pairs]
    rows += [{"split": split, "stage": "luminaire", "gt_id": None, "asset_key": int(AL.asset_key[p]),
              "distance_m": None, "outcome": "FP"} for p in up]
    rows += [{"split": split, "stage": "luminaire", "gt_id": GL.gt_id[g], "asset_key": None,
              "distance_m": None, "outcome": "FN"} for g in ug]

    # recall without gsv_visual GT (OD-008); decisions use all points
    nv = GL.source != "gsv_visual"
    tp_nv = sum(1 for _, g, _ in pairs if nv.iloc[g])
    rec_nv = tp_nv / int(nv.sum()) if nv.sum() else None

    # sensitivity (report only)
    sens = {}
    for r in m["sensitivity_radii_m"]:
        pr, _, _ = hungarian_match(AL[["x", "y"]].to_numpy(), GL[["x", "y"]].to_numpy(), r)
        sens[str(r)] = len(pr) / len(GL) if len(GL) else None

    # pole stage (OD-002 a)
    pp, pup, pug = hungarian_match(A[["x", "y"]].to_numpy(), G[["x", "y"]].to_numpy(), R)
    pole = prf(len(pp), len(pup), len(pug))
    pole["available"] = bool((~G.has_luminaire).any())

    # FN diagnostics
    fn_gt = GL.iloc[ug]
    unlit = A[~A.has_luminaire]
    fn_not_lit = 0
    if len(fn_gt) and len(unlit):
        pr, _, _ = hungarian_match(unlit[["x", "y"]].to_numpy(), fn_gt[["x", "y"]].to_numpy(), R)
        fn_not_lit = len(pr)
    fp_l = AL.iloc[up]
    fn_misloc = 0
    if len(fn_gt) and len(fp_l):
        D = cdist(fn_gt[["x", "y"]].to_numpy(), fp_l[["x", "y"]].to_numpy())
        fn_misloc = int(((D > R) & (D <= 2 * R)).any(1).sum())

    # FP aggregate categories (automatable ones; the rest pending visual review)
    tp_l = AL.iloc[[p for p, _, _ in pairs]]
    fp_cat = {"duplicate": 0, "non_lit_utility_pole": 0, "pending_review": 0}
    gt_unlit = G[~G.has_luminaire]
    for _, r in fp_l.iterrows():
        xy = np.array([[r.x, r.y]])
        if len(tp_l) and cdist(xy, tp_l[["x", "y"]].to_numpy()).min() <= 2 * eps_m:
            fp_cat["duplicate"] += 1
        elif len(gt_unlit) and cdist(xy, gt_unlit[["x", "y"]].to_numpy()).min() <= R:
            fp_cat["non_lit_utility_pole"] += 1
        else:
            fp_cat["pending_review"] += 1

    metrics = {
        "luminaire": lum,
        "luminaire_recall_excl_gsv_visual": rec_nv,
        "gt_gsv_visual_count": int((~nv).sum()),
        "pole": pole,
        "localization": _loc([d for _, _, d in pairs]),
        "pole_localization": _loc([d for _, _, d in pp]),
        "sensitivity_recall_by_radius": sens,
        "fn_diagnostics": {"fn_detected_not_lit": fn_not_lit, "fn_mislocated": fn_misloc},
        "fp_categories": fp_cat,
        "fn_causes": "pending JC",
    }
    return metrics, pd.DataFrame(rows)
