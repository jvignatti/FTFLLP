"""Match labelled poles (with their sightings) to a run's predicted poles. Shared by the exam scorer
(src/evaluation/holdout.py) and the dev scorer on AI labels (src/refine/devset.py), so both count the same way.

A labelled pole matches the predicted pole that shares one of its sightings (same image, pole-box IoU >= 0.7);
otherwise the nearest predicted pole within 3 m.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

IOU_MIN = 0.7
RADIUS_M = 3.0


def iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def match(P: pd.DataFrame, assets: pd.DataFrame, obs: pd.DataFrame) -> list[int | None]:
    """P needs x, y, sightings=[[image_id, [x0,y0,x1,y1]], ...]. Returns matched asset_key (or None) per row."""
    ob = obs.set_index("obs_id")
    by_img: dict[int, list] = {}
    for a in assets.itertuples():
        for m in a.member_obs:
            if m in ob.index:
                r = ob.loc[m]
                by_img.setdefault(int(r.image_id), []).append((int(a.asset_key), (r.x0, r.y0, r.x1, r.y1)))
    xy = assets[["x", "y"]].to_numpy()
    out = []
    for p in P.itertuples():
        hit = None
        for iid, box in p.sightings:
            for k, b in by_img.get(int(iid), []):
                if iou(box, b) >= IOU_MIN:
                    hit = k
                    break
            if hit is not None:
                break
        if hit is None and len(xy):
            d = np.hypot(xy[:, 0] - p.x, xy[:, 1] - p.y)
            if d.min() <= RADIUS_M:
                hit = int(assets.asset_key.iloc[int(d.argmin())])
        out.append(hit)
    return out


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return None
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(c - h, 3), round(c + h, 3)]


def light_metrics(P: pd.DataFrame, assets: pd.DataFrame, obs: pd.DataFrame) -> dict:
    """Light-call precision / recall / F1 of a run against labelled poles (label column; 'unsure' excluded)."""
    P = P[P.label != "unsure"].reset_index(drop=True)
    hit = match(P, assets, obs)
    lit = dict(zip(assets.asset_key.astype(int), assets.has_luminaire.astype(bool)))
    called = np.array([h is not None and lit.get(h, False) for h in hit], bool)
    is_light = (P.label == "light").to_numpy()
    tp = int(np.sum(is_light & called)); fp = int(np.sum(~is_light & called)); fn = int(np.sum(is_light & ~called))
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else 0.0
    return {"poles_scored": int(len(P)), "lights": int(is_light.sum()), "tp": tp, "fp": fp, "fn": fn,
            "precision": None if prec is None else round(prec, 4), "recall": None if rec is None else round(rec, 4),
            "f1": round(f1, 4), "precision_ci95": wilson(tp, tp + fp), "recall_ci95": wilson(tp, tp + fn),
            "fp_by_label": {k: int(np.sum((P.label == k).to_numpy() & called)) for k in ("no_light", "not_pole")},
            "unmatched": int(sum(h is None for h in hit)), "_hit": hit, "_called": called.tolist()}
