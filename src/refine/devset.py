"""DEV set = Codex's own labels on non-holdout poles. The only score Codex may see and tune on.

Built from a labeling round: poles that touch DECIDE or EXAM are dropped (DECIDE blind labels are for the
agreement check only), 'unsure' and low-confidence labels are dropped. Stored locally with its hash.

    python -m src.refine.devset eval [--out DIR]    # run the pipeline with the current code + config, score DEV
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from src.utils.hashing import sha256_file
from src.utils.io import DATA_PROCESSED, SHARED_PROCESSED
from src.utils.polematch import light_metrics

DEVSET = SHARED_PROCESSED / "refine" / "devset.json"   # read-only for sandboxed worktrees
MIN_CONFIDENCE = 0.7


def build(label_id: str, state_dir: Path, membership: list) -> dict:
    work = DATA_PROCESSED / "refine" / label_id
    lab = pd.read_json(work / "labels.json")
    polemap = pd.read_json(work / "polemap.json")
    assets = pd.read_parquet(state_dir / "assets.parquet").assign(_side=membership)
    obs = pd.read_parquet(state_dir / "observations.parquet").set_index("obs_id")
    keep = assets[assets._side.isna()].set_index("asset_key")
    lab = lab[lab.asset_key.isin(keep.index) & (lab.label != "unsure") & (lab.confidence >= MIN_CONFIDENCE)]
    files = dict(zip(polemap.asset_key, polemap.files))
    rows = []
    for r in lab.itertuples():
        a = keep.loc[r.asset_key]
        sig = [[int(obs.loc[m].image_id), [float(obs.loc[m].x0), float(obs.loc[m].y0), float(obs.loc[m].x1), float(obs.loc[m].y1)]]
               for m in a.member_obs if m in obs.index]
        rows.append({"dev_id": f"D{len(rows):03d}", "label": r.label, "confidence": float(r.confidence),
                     "x": float(a.x), "y": float(a.y), "sightings": sig, "images": files.get(r.asset_key, []),
                     "source": label_id})
    DEVSET.parent.mkdir(parents=True, exist_ok=True)
    DEVSET.write_text(json.dumps(rows), encoding="utf-8")
    by = pd.Series([r["label"] for r in rows]).value_counts().to_dict()
    return {"devset_poles": len(rows), "by_label": by, "min_confidence": MIN_CONFIDENCE, "sha256": sha256_file(DEVSET)}


def load() -> pd.DataFrame:
    return pd.DataFrame(json.loads(DEVSET.read_text(encoding="utf-8")))


def evaluate(out_dir: Path | None = None) -> dict:
    """Run the pipeline with the code + config in THIS checkout and score it on DEV (AI labels)."""
    from src.pipeline.stages import effective_configs, run_stages
    from src.sampling.manifest import load_manifest, panos_path
    cfg = effective_configs()
    manifest, mh = load_manifest()
    panos = pd.read_parquet(panos_path())
    obs, assets, info = run_stages(cfg, manifest, mh, panos)
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        obs.to_parquet(out_dir / "observations.parquet", index=False)
        assets.to_parquet(out_dir / "assets.parquet", index=False)
    D = load()
    m = light_metrics(D, assets, obs)
    hit, called = m.pop("_hit"), m.pop("_called")
    D = D[D.label != "unsure"].reset_index(drop=True)
    fails = []
    for i, r in D.iterrows():
        if (r.label == "light") != called[i]:
            fails.append({"dev_id": r.dev_id, "ai_label": r.label, "called_lit": called[i],
                          "matched_pole": hit[i] is not None, "images": r.images})
    return {"dev": m, "assets": len(assets), "assets_lit": int(assets.has_luminaire.sum()),
            "pole_detections": info["pole_detections"], "failures": fails}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["eval"])
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    r = evaluate(a.out)
    json.dump(r, sys.stdout, indent=1)
