"""Generic one-to-one Hungarian matching within a radius (used by evaluation and by the GMP verifier)."""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist


def hungarian_match(pred_xy, ref_xy, radius_m: float):
    """Return (pairs[(pred_idx, ref_idx, dist)], unmatched_pred_idx, unmatched_ref_idx); dist == radius matches."""
    pred_xy = np.asarray(pred_xy, float).reshape(-1, 2)
    ref_xy = np.asarray(ref_xy, float).reshape(-1, 2)
    if len(pred_xy) == 0 or len(ref_xy) == 0:
        return [], list(range(len(pred_xy))), list(range(len(ref_xy)))
    D = cdist(pred_xy, ref_xy)
    big = radius_m * 1e3 + D.max() + 1.0
    r, c = linear_sum_assignment(np.where(D <= radius_m, D, big))
    pairs = [(int(i), int(j), float(D[i, j])) for i, j in zip(r, c) if D[i, j] <= radius_m]
    mp, mr = {p for p, _, _ in pairs}, {g for _, g, _ in pairs}
    return pairs, [i for i in range(len(pred_xy)) if i not in mp], [j for j in range(len(ref_xy)) if j not in mr]
