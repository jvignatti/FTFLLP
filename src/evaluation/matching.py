"""One-to-one Hungarian matching within a radius (02_evaluation_protocol.md §2)."""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist


def hungarian_match(pred_xy: np.ndarray, gt_xy: np.ndarray, radius_m: float):
    """Return (pairs[(pred_idx, gt_idx, dist)], unmatched_pred_idx, unmatched_gt_idx).

    Pairs farther than radius_m are unmatched. Distance == radius counts as a match.
    """
    pred_xy = np.asarray(pred_xy, float).reshape(-1, 2)
    gt_xy = np.asarray(gt_xy, float).reshape(-1, 2)
    if len(pred_xy) == 0 or len(gt_xy) == 0:
        return [], list(range(len(pred_xy))), list(range(len(gt_xy)))
    D = cdist(pred_xy, gt_xy)
    big = radius_m * 1e3 + D.max() + 1.0
    C = np.where(D <= radius_m, D, big)
    r, c = linear_sum_assignment(C)
    pairs = [(int(i), int(j), float(D[i, j])) for i, j in zip(r, c) if D[i, j] <= radius_m]
    mp = {p for p, _, _ in pairs}
    mg = {g for _, g, _ in pairs}
    return pairs, [i for i in range(len(pred_xy)) if i not in mp], [j for j in range(len(gt_xy)) if j not in mg]


def prf(tp: int, fp: int, fn: int) -> dict:
    rec = tp / (tp + fn) if tp + fn else None
    prec = tp / (tp + fp) if tp + fp else None
    f1 = (2 * rec * prec / (rec + prec)) if rec and prec else (0.0 if rec is not None and prec is not None else None)
    return {"recall": rec, "precision": prec, "f1": f1, "tp": tp, "fp": fp, "fn": fn,
            "gt_total": tp + fn, "pred_total": tp + fp}
