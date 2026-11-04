"""The ONLY reader of ground truth in the repo.

- Path comes from FTFLLP_GT_DIR (outside the repo).
- Hash checked against data/raw/file_hashes.json before parsing.
- Contents are returned in memory to src/evaluation only; never printed, logged or written.
"""
from __future__ import annotations

import os
from pathlib import Path

import geopandas as gpd
import pandas as pd

from src.utils.hashing import verify
from src.utils.io import REPO_ROOT

GT_ENV = "FTFLLP_GT_DIR"
REQUIRED = ("gt_id", "has_luminaire", "source")


def gt_dir() -> Path:
    d = os.environ.get(GT_ENV)
    if not d:
        raise RuntimeError(f"{GT_ENV} is not set")
    p = Path(d).resolve()
    if p == REPO_ROOT or REPO_ROOT in p.parents:
        raise RuntimeError(f"{GT_ENV} must be outside the repo tree")
    return p


def gt_file(split: str, eval_cfg: dict) -> Path:
    return gt_dir() / eval_cfg["ground_truth"]["files"][split]


def registry_name(split: str, eval_cfg: dict) -> str:
    return eval_cfg["ground_truth"]["files"][split]


def available(split: str, eval_cfg: dict) -> bool:
    from src.utils.hashing import registered
    try:
        return gt_file(split, eval_cfg).exists() and registered("ground_truth", registry_name(split, eval_cfg)) is not None
    except RuntimeError:
        return False


def load(split: str, eval_cfg: dict, metric_crs: str) -> tuple[pd.DataFrame, str]:
    """Return (DataFrame[gt_id, x, y, has_luminaire, source, split], sha256)."""
    path = gt_file(split, eval_cfg)
    digest = verify("ground_truth", registry_name(split, eval_cfg), path)
    g = gpd.read_file(path)
    missing = [c for c in REQUIRED if c not in g.columns]
    if missing:
        raise ValueError(f"GT {split} missing columns {missing}")
    if g.crs is None:
        g = g.set_crs(4326)
    g = g.to_crs(metric_crs)
    df = pd.DataFrame({
        "gt_id": g.gt_id.astype(str), "x": g.geometry.x, "y": g.geometry.y,
        "has_luminaire": g.has_luminaire.map(_bool), "source": g.source.astype(str).str.lower(),
        "split": split,
    })
    return df, digest


def _bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "yes", "y", "t")
    return bool(v)


def register_hashes(eval_cfg: dict) -> dict[str, str]:
    """Hash GT files (bytes only, never parsed) and register them. Returns {split: 'registered'|'missing'}."""
    from src.utils.hashing import register, sha256_file
    out = {}
    for split in eval_cfg["ground_truth"]["files"]:
        p = gt_file(split, eval_cfg)
        if p.exists():
            register("ground_truth", registry_name(split, eval_cfg), sha256_file(p))
            out[split] = "registered"
        else:
            out[split] = "missing"
    return out


def env_status() -> dict[str, str]:
    return {GT_ENV: "set" if os.environ.get(GT_ENV) else "unset"}
