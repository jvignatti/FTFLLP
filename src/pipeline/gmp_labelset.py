"""GMP-pole label sets (OD-021): one candidate per GMP pole, one picture each, one variable (light / no light).

The picture is chosen by camera geometry from EXISTING 90-degree images (no new requests): the review
server's representative view for a pole without detections (nearest pano 3-30 m whose view covers the GMP
position, pole position projected as a line). Labels go to the exam store outside the repo.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.priors import gmp
from src.utils.io import DATA_PROCESSED, load_config


def build(corridor: str, name: str) -> dict:
    s = load_config("sampling")
    G = gmp.load_poles(s["crs"]["metric"], corridor)
    out = DATA_PROCESSED / "labelsets" / name
    out.mkdir(parents=True, exist_ok=True)
    a = pd.DataFrame({
        "asset_key": G.gmp_id.astype(int).values, "x": G.x.values, "y": G.y.values,
        "has_luminaire": False, "luminaire_count": 1, "luminaire_score": 0.0, "pole_score": 0.0,
        "n_observations": 0, "n_panos": 0, "n_triangulated": 0, "capture_date_min": None, "capture_date_max": None,
        "best_image_id": -1, "member_obs": [[] for _ in range(len(G))], "candidate_source": "gmp",
        "gmp_id": G.gmp_id.astype(int).values, "poleuse": G.POLEUSE.values})
    a.to_parquet(out / "assets.parquet", index=False)
    pd.DataFrame({"obs_id": pd.Series([], dtype=str)}).to_parquet(out / "observations.parquet", index=False)
    (out / "corridor.txt").write_text(corridor)
    (out / "blind.flag").write_text("prediction-blind labelling (OD-021)")
    (out / "binary.flag").write_text("one variable: light / no light (+ skip, excluded) (OD-021)")
    return {"gmp_poles": len(a), "poleuse": G.POLEUSE.value_counts().to_dict(), "dir": str(out)}
