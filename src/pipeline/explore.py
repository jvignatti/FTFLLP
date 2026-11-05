"""Pre-GT candidate runs: iter_001 + one change each, compared with GMP-agreement diagnostics.

Not iterations: no accept/reject, nothing written to accepted_overrides or the registry.
Outputs: experiments/<explore_id>/summary.{json,md} (aggregate numbers only, committed) and
per-candidate outputs + QA maps under data/processed/ (gitignored: GSV-derived coordinates).
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import yaml
from shapely import points as shp_points

from src.imagery.gsv import billable_requests_total
from src.priors import gmp, verify
from src.sampling.corridor import load_corridor
from src.sampling.manifest import PANOS, load_manifest
from src.pipeline.stages import effective_configs, run_stages
from src.tracking.qa_map import write_qa_map
from src.utils.io import CONFIG_DIR, DATA_PROCESSED, EXPERIMENTS, set_dotted, write_json

CORRIDOR = "montpelier_main"


def _stats(name, change, obs, assets, info, gmp_poles, line, runtime) -> dict:
    off = np.asarray(line.distance(shp_points(assets[["x", "y"]].to_numpy()))) if len(assets) else np.array([])
    ag = verify.agreement(assets, gmp_poles, 10.0)
    row = {
        "candidate": name, "change": change,
        "pole_detections": info["pole_detections"],
        "located_share": round(float((obs.method != "none").mean()), 3) if len(obs) else None,
        "assets": len(assets), "assets_lit": info["assets_lit"],
        "assets_per_gmp_pole": ag["assets_per_gmp_pole"],
        "gmp_coverage_10m": ag["gmp_coverage"],
        "gmp_match_median_m": ag["match_dist_median_m"], "gmp_match_p90_m": ag["match_dist_p90_m"],
        "assets_beyond_15m_of_gmp": ag["assets_beyond_15m_of_any_gmp"],
        "centreline_offset_median_m": round(float(np.median(off)), 1) if len(off) else None,
        "runtime_s": round(runtime, 1),
    }
    if "gmp_status" in assets:
        row["gmp_status"] = assets.gmp_status.value_counts().to_dict()
    return row


def run(explore_id: str = "explore_001") -> list[dict]:
    with open(CONFIG_DIR / "candidates.yaml", encoding="utf-8") as f:
        spec = yaml.safe_load(f)
    base = effective_configs()
    manifest, man_hash = load_manifest()
    panos = pd.read_parquet(PANOS)
    line, _ = load_corridor(CORRIDOR, base["sampling"])
    crs = base["sampling"]["crs"]["metric"]
    G = gmp.load_poles(crs)
    calls0 = billable_requests_total()
    plan = [("iter_001", "baseline (reference)", base)] + [
        (k, v["change"], set_dotted(base, v["key"], v["value"])) for k, v in spec["candidates"].items()]
    rows = []
    for name, change, cfg in plan:
        t = time.time()
        obs, assets, info = run_stages(cfg, manifest, man_hash, panos)
        out = DATA_PROCESSED / explore_id / name
        out.mkdir(parents=True, exist_ok=True)
        obs.to_parquet(out / "observations.parquet", index=False)
        assets.to_parquet(out / "assets.parquet", index=False)
        write_qa_map(f"{explore_id}_{name}", assets, obs, manifest, panos, crs, line, gmp_poles=G)
        rows.append(_stats(name, change, obs, assets, info, G, line, time.time() - t))
        print(json.dumps(rows[-1]))
    if billable_requests_total() != calls0:
        raise RuntimeError("exploration made API calls — it must use the cache only")
    _write_summary(explore_id, rows, spec, man_hash)
    return rows


def _write_summary(explore_id, rows, spec, man_hash):
    d = EXPERIMENTS / explore_id
    write_json(d / "summary.json", {"explore_id": explore_id, "manifest": man_hash, "gmp_role": "pipeline prior / verifier (OD-010); NOT ground truth", "rows": rows})
    cols = [("candidate", "Candidate"), ("assets", "Assets"), ("assets_lit", "Lit"), ("assets_per_gmp_pole", "Assets / GMP pole"),
            ("gmp_coverage_10m", "GMP poles hit ≤10 m"), ("gmp_match_median_m", "Median dist to GMP (m)"),
            ("assets_beyond_15m_of_gmp", "Assets >15 m from any GMP"), ("centreline_offset_median_m", "Median offset from centreline (m)"),
            ("located_share", "Detections located")]
    L = [f"# {explore_id} — pre-GT candidates vs iter_001", "",
         "Each candidate = iter_001 + exactly one change (`config/candidates.yaml`). **Not iterations:** no accept/reject until JC's ground truth exists.",
         "GMP poles are a pipeline input (OD-010), so these are agreement diagnostics, not accuracy. 99 GMP poles lie within 30 m of the corridor; city-owned standards are not in GMP.", "",
         "| " + " | ".join(c[1] for c in cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        L.append("| " + " | ".join(str(r.get(k, "")) for k, _ in cols) + " |")
    L += ["", "## Changes", ""] + [f"- **{r['candidate']}**: {r['change']}" for r in rows]
    st = [r for r in rows if "gmp_status" in r]
    if st:
        L += ["", "## GMP verifier status (C5)", ""] + [f"- {k}: {v}" for k, v in st[0]["gmp_status"].items()]
    (d / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
