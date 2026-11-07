"""Benchmark label sets (OD-020): prediction-blind candidates for JC to label.

Candidates = every predicted pole of the frozen run + every GMP pole with no predicted pole within 10 m
(so missed poles/lights are labelable). Display zooms (for labelling only, never scored by the pipeline):
re-aimed from the pole's own sighting for predicted poles, aimed at the GMP position for GMP-only ones.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from src.priors import gmp
from src.sampling.manifest import load_manifest, panos_path
from src.sampling.zoom import download, plan, plan_by_sighting
from src.utils.io import DATA_PROCESSED, load_config

GMP_ONLY_RADIUS_M = 10.0
GMP_KEY_OFFSET = 900000


def build_label_set(bench: str, corridor: str, client, camera_height_m: float) -> dict:
    run = DATA_PROCESSED / "benchmark" / bench / "frozen_run"
    out = DATA_PROCESSED / "benchmark" / bench / "label_set"
    a = pd.read_parquet(run / "assets.parquet")
    o = pd.read_parquet(run / "observations.parquet")
    s = load_config("sampling")
    crs = s["crs"]["metric"]
    G = gmp.load_poles(crs, corridor)
    d, _ = cKDTree(a[["x", "y"]].to_numpy()).query(G[["x", "y"]].to_numpy()) if len(a) else (np.full(len(G), np.inf), None)
    only = G[d > GMP_ONLY_RADIUS_M].reset_index(drop=True)
    pred = a.assign(candidate_source="predicted")
    gonly = pd.DataFrame({
        "asset_key": GMP_KEY_OFFSET + np.arange(len(only)), "x": only.x.values, "y": only.y.values,
        "has_luminaire": False, "luminaire_count": 1, "luminaire_score": 0.0, "pole_score": 0.0,
        "n_observations": 0, "n_panos": 0, "n_triangulated": 0, "capture_date_min": None, "capture_date_max": None,
        "best_image_id": -1, "member_obs": [[] for _ in range(len(only))], "candidate_source": "gmp_only",
        "gmp_id": only.gmp_id.values})
    cand = pd.concat([pred, gonly], ignore_index=True)
    # display zooms (labelling only): re-aimed for predicted, GMP-aimed for GMP-only
    m, _ = load_manifest(corridor)
    p = pd.read_parquet(panos_path(corridor))
    z = s["zoom"]
    zp = pd.concat([plan_by_sighting(pred, o, m, p, z, camera_height_m),
                    plan(gonly, p, z, camera_height_m)], ignore_index=True)
    zm, zh = download(zp, client, corridor, z, aim="sighting_azimuth")
    out.mkdir(parents=True, exist_ok=True)
    cand.to_parquet(out / "assets.parquet", index=False)
    o.to_parquet(out / "observations.parquet", index=False)
    (out / "corridor.txt").write_text(corridor)
    (out / "blind.flag").write_text("prediction-blind labelling (OD-020)")
    return {"candidates": len(cand), "predicted": len(pred), "gmp_only": len(gonly),
            "display_zooms": len(zm), "display_zoom_manifest": zh}
