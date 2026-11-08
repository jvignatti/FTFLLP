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


SNAP_MAX_M = 2.5      # OD-021 matching rule (pre-registered, commit aeacfba)


def snap(name: str) -> dict:
    """Apply the OD-021 matching rule: GMP pole -> nearest detected pole (Stage-1 box) in its chosen picture
    within 2.5 m, else auto-skip. Keeps only matched poles in the label set; records every decision."""
    import json
    from src.geolocation.camera import focal_px
    from src.pipeline.stages import effective_configs, get_detections
    from src.review.server import Store
    from src.sampling.manifest import load_manifest
    out = DATA_PROCESSED / "labelsets" / name
    corridor = (out / "corridor.txt").read_text().strip()
    m, mh = load_manifest(corridor)
    det, dkey = get_detections(effective_configs(), m, mh)          # cached Stage-1 boxes, no recompute
    st = Store()
    run = f"labelsets/{name}"
    a, _ = st.run(run)
    keep, log = [], []
    for row in a.itertuples():
        r = st.representative(run, int(row.asset_key))
        if r is None:
            log.append({"gmp_id": int(row.asset_key), "status": "auto_skip_no_view"})
            continue
        (ub, vb), (ut, vt) = r["pole_line"]
        u = (ub + ut) / 2
        d = det[det.image_id == r["image_id"]]
        if d.empty:
            log.append({"gmp_id": int(row.asset_key), "status": "auto_skip_no_detected_pole", "image_id": r["image_id"]})
            continue
        cx = ((d.x0 + d.x1) / 2).to_numpy()
        i = int(np.argmin(np.abs(cx - u)))
        off_m = float(r["range_m"] * abs(cx[i] - u) / focal_px(640, 90.0))
        if off_m > SNAP_MAX_M:
            log.append({"gmp_id": int(row.asset_key), "status": "auto_skip_no_pole_within_2.5m",
                        "image_id": r["image_id"], "nearest_offset_m": round(off_m, 2)})
            continue
        b = d.iloc[i]
        keep.append(row.Index)
        a.loc[row.Index, "rep_image_id"] = int(r["image_id"])
        a.loc[row.Index, "rep_box"] = json.dumps([float(b.x0), float(b.y0), float(b.x1), float(b.y1)])
        a.loc[row.Index, "rep_range_m"] = r["range_m"]
        a.loc[row.Index, "snap_offset_m"] = round(off_m, 2)
        log.append({"gmp_id": int(row.asset_key), "status": "snapped", "image_id": int(r["image_id"]),
                    "offset_m": round(off_m, 2)})
    a2 = a.loc[keep].drop(columns=["lon", "lat"], errors="ignore")
    a2.to_parquet(out / "assets.parquet", index=False)
    meta = {"rule": "OD-021: nearest detected pole within 2.5 m, else auto-skip (commit aeacfba)",
            "detection_cache_key": dkey, "gmp_poles": len(a), "snapped": len(keep),
            "auto_skipped": len(a) - len(keep), "decisions": log}
    (out / "matching.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    from collections import Counter
    return {"gmp_poles": len(a), "snapped": len(keep), "by_status": dict(Counter(x["status"] for x in log)),
            "snap_offset_median_m": round(float(np.median([x["offset_m"] for x in log if x["status"] == "snapped"])), 2)}
