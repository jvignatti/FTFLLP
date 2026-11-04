"""Multi-view bearing triangulation with ground-plane fallback (iter_002 change).

Deterministic greedy consensus:
  1. Candidate pairs: observations from different panos, pano baseline <= max_baseline_m,
     2D rays intersecting in front of both cameras within max_range_m, ray angle >=
     min_ray_angle_deg.
  2. Seeds processed by pole score (desc). For each unused seed, every candidate pair
     intersection is scored by how many unused rays (one per pano) pass within ray_gap_m
     of it. Best support wins (ties: closest to seed's ground-plane point, then nearest).
  3. Least-squares intersection over the supporters, supporters re-collected once, refit.
  4. Members get the triangulated point; everything else falls back to ground-plane.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src.utils.geo import unit_from_bearing


def ls_intersection(origins: np.ndarray, dirs: np.ndarray) -> np.ndarray:
    """Least-squares point minimising squared perpendicular distance to 2D lines."""
    A = np.zeros((2, 2))
    b = np.zeros(2)
    for o, d in zip(origins, dirs):
        d = d / np.linalg.norm(d)
        P = np.eye(2) - np.outer(d, d)
        A += P
        b += P @ o
    return np.linalg.solve(A, b)


def pair_intersection(o1, d1, o2, d2):
    """Return (point, t1, t2) of 2D line intersection, or None if parallel."""
    M = np.column_stack([d1, -d2])
    det = np.linalg.det(M)
    if abs(det) < 1e-9:
        return None
    t1, t2 = np.linalg.solve(M, o2 - o1)
    return o1 + t1 * d1, t1, t2


def ray_residual(p, o, d) -> tuple[float, float]:
    """(perpendicular distance, forward distance) from point p to ray (o, d)."""
    v = p - o
    t = float(v @ d)
    return float(abs(v[0] * d[1] - v[1] * d[0])), t


def triangulate(obs: pd.DataFrame, cfg: dict, max_range_m: float) -> pd.DataFrame:
    """obs needs: pano_id, cam_x, cam_y, azimuth_deg, pole_score, gp_x, gp_y (NaN if invalid).

    Returns a copy with x, y, method, tri_group, n_rays.
    """
    t = cfg["triangulation"]
    max_base, min_ang, gap = t["max_baseline_m"], t["min_ray_angle_deg"], t["ray_gap_m"]
    n = len(obs)
    O = obs[["cam_x", "cam_y"]].to_numpy(float)
    D = np.array([unit_from_bearing(a) for a in obs.azimuth_deg])
    pano = obs.pano_id.to_numpy()
    gp = obs[["gp_x", "gp_y"]].to_numpy(float)
    order = np.argsort(-obs.pole_score.to_numpy(), kind="stable")
    used = np.zeros(n, bool)
    group = np.full(n, -1)
    pts = np.full((n, 2), np.nan)
    nrays = np.ones(n, int)
    gid = 0

    def supporters(p, pool_mask):
        best: dict[str, tuple[float, int]] = {}
        for k in np.flatnonzero(pool_mask):
            r, fwd = ray_residual(p, O[k], D[k])
            if fwd <= 0 or fwd > max_range_m or r > gap:
                continue
            if pano[k] not in best or r < best[pano[k]][0]:
                best[pano[k]] = (r, k)
        return [k for _, k in best.values()]

    for i in order:
        if used[i]:
            continue
        free = ~used
        cand = []
        near = np.flatnonzero(free & (pano != pano[i]) &
                              (np.hypot(*(O - O[i]).T) <= max_base))
        for j in near:
            ang = math.degrees(math.acos(np.clip(abs(D[i] @ D[j]), -1, 1)))
            if ang < min_ang:
                continue
            res = pair_intersection(O[i], D[i], O[j], D[j])
            if res is None:
                continue
            p, t1, t2 = res
            if t1 <= 0 or t2 <= 0 or t1 > max_range_m or t2 > max_range_m:
                continue
            sup = supporters(p, free)
            if i not in sup:
                continue
            dgp = np.hypot(*(p - gp[i])) if not np.isnan(gp[i]).any() else np.inf
            cand.append((-len(sup), dgp, t1, int(j), p, sup))
        if not cand:
            continue
        cand.sort(key=lambda c: (c[0], c[1], c[2], c[3]))
        sup = cand[0][5]
        p = ls_intersection(O[sup], D[sup])
        sup2 = supporters(p, free)
        if i in sup2 and len(sup2) >= 2:
            sup = sup2
            p = ls_intersection(O[sup], D[sup])
        if len(set(pano[sup])) < 2:
            continue
        for k in sup:
            used[k] = True
            group[k] = gid
            pts[k] = p
            nrays[k] = len(sup)
        gid += 1

    out = obs.copy()
    tri = group >= 0
    out["x"] = np.where(tri, pts[:, 0], gp[:, 0])
    out["y"] = np.where(tri, pts[:, 1], gp[:, 1])
    out["method"] = np.where(tri, "triangulation", np.where(np.isnan(gp[:, 0]), "none", "ground_plane"))
    out["tri_group"] = group
    out["n_rays"] = np.where(tri, nrays, 1)
    return out
