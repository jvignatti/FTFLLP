"""Apply a chain's final accepted configuration, unchanged, to any corridor (e.g. Barre St exploration).

Outputs go to data/processed/apply_<chain>/<corridor>/ (gitignored) so each run stays isolated and shows
up in the review tool. Exploration results are observations only: they never feed a parameter choice.
"""
from __future__ import annotations

import json

import pandas as pd
import yaml

from src.pipeline.stages import effective_configs, run_stages
from src.priors import gmp, verify
from src.sampling.manifest import load_manifest, panos_path
from src.utils.io import CONFIG_DIR, DATA_PROCESSED, EXPERIMENTS, set_dotted


def chain_config(chain_id: str, extra: dict | None = None) -> tuple[dict, list[str]]:
    log = json.loads((EXPERIMENTS / chain_id / "chain.json").read_text(encoding="utf-8"))
    spec = yaml.safe_load((CONFIG_DIR / "overnight_chain.yaml").read_text(encoding="utf-8"))
    cfg, applied = effective_configs(), []
    for s in log["steps"][1:]:
        if s["accepted"]:
            cfg = set_dotted(cfg, spec["steps"][s["step"]]["key"], s["value"])
            applied.append(s["change"])
    for k, v in (extra or {}).items():
        cfg = set_dotted(cfg, k, v)
        applied.append(f"{k} = {v}")
    return cfg, applied


def run_corridor(chain_id: str, corridor: str, extra: dict | None = None, tag: str | None = None) -> dict:
    cfg, applied = chain_config(chain_id, extra)
    manifest, mh = load_manifest(corridor)
    panos = pd.read_parquet(panos_path(corridor))
    obs, assets, info = run_stages(cfg, manifest, mh, panos, corridor)
    out = DATA_PROCESSED / f"apply_{chain_id}" / (tag or corridor)
    out.mkdir(parents=True, exist_ok=True)
    obs.to_parquet(out / "observations.parquet", index=False)
    assets.to_parquet(out / "assets.parquet", index=False)
    (out / "corridor.txt").write_text(corridor, encoding="utf-8")
    ag = verify.agreement(assets, gmp.load_poles(cfg["sampling"]["crs"]["metric"], corridor), 10.0)
    res = {"chain": chain_id, "corridor": corridor, "tag": tag or corridor, "config_changes": applied,
           "images": len(manifest), "pole_detections": info["pole_detections"], "assets": len(assets),
           "assets_lit": int(assets.has_luminaire.sum()), "gmp_poles": ag["gmp_poles"],
           "gmp_coverage": ag["gmp_coverage"], "assets_per_gmp_pole": ag["assets_per_gmp_pole"]}
    if "gmp_status" in assets:
        res["gmp_status"] = assets.gmp_status.value_counts().to_dict()
    if "zoom_score" in assets:
        res["assets_with_zoom"] = int(assets.zoom_score.notna().sum())
    return res
