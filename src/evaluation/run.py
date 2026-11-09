"""Evaluation entry point. Pipeline code calls this with predicted assets; GT never leaves this package."""
from __future__ import annotations

import pandas as pd

from src.evaluation import ground_truth as gtm
from src.evaluation.fn_pack import write_pack
from src.evaluation.metrics import evaluate_split


def gt_ready(eval_cfg: dict) -> dict[str, bool]:
    return {s: gtm.available(s, eval_cfg) for s in ("DEV", "VAL")}


def evaluate(iter_id: str, assets: pd.DataFrame, line, cfgs: dict, panos: pd.DataFrame | None = None,
             manifest: pd.DataFrame | None = None, fn_pack: bool = False) -> tuple[dict, pd.DataFrame, dict]:
    """Return (metrics {DEV, VAL}, matches [IDs + distances only], gt_hashes)."""
    ev, crs = cfgs["evaluation"], cfgs["sampling"]["crs"]["metric"]
    eps = cfgs["geolocation"]["dedup"]["eps_m"]
    dev, h_dev = gtm.load("DEV", ev, crs)
    val, h_val = gtm.load("VAL", ev, crs)
    m_dev, x_dev = evaluate_split("DEV", assets, dev, line, ev, eps)
    m_val, x_val = evaluate_split("VAL", assets, val, line, ev, eps, dev_gt=dev)
    matches = pd.concat([x_dev, x_val], ignore_index=True)
    matches.insert(0, "iter_id", iter_id)
    if fn_pack and panos is not None and manifest is not None:
        fn_ids = set(x_val.loc[x_val.outcome == "FN", "gt_id"])
        write_pack(iter_id, val[val.gt_id.isin(fn_ids)], panos, manifest,
                   cfgs["geolocation"]["camera"]["height_m"])
    # DEV is free for point-level inspection: per-point distances (IDs only) for calibration
    dev_points = x_dev[x_dev.stage == "luminaire"][["gt_id", "asset_key", "distance_m", "outcome"]].to_dict("records")
    m_dev["points"] = dev_points
    return {"DEV": m_dev, "VAL": m_val}, matches, {"DEV": h_dev, "VAL": h_val}


def register_gt(eval_cfg: dict) -> dict[str, str]:
    return gtm.register_hashes(eval_cfg)


def gt_env_status() -> dict[str, str]:
    return gtm.env_status()


# --- human-label exam (OD-016); the pipeline and the refinement loop reach it only through these ---
def holdout_score(split: str, assets, obs) -> dict:
    from src.evaluation import holdout
    if split not in ("DECIDE", "EXAM"):
        raise ValueError(split)
    return holdout.score(split, assets, obs)


def holdout_exclusion_mask(assets, obs):
    from src.evaluation import holdout
    return holdout.exclusion_mask(assets, obs)


def holdout_membership(assets, obs) -> list:
    from src.evaluation import holdout
    return holdout.membership(assets, obs)


def protected_pattern() -> str:
    from src.evaluation import holdout
    return holdout.protected_pattern()


def holdout_agreement(split: str, ai_labels: dict, assets, obs) -> dict:
    """AI-labeler agreement with JC; DECIDE only (EXAM poles never reach the labeler)."""
    from src.evaluation import holdout
    if split != "DECIDE":
        raise ValueError("agreement is measured on DECIDE only")
    return holdout.agreement(split, ai_labels, assets, obs)


def label_intake_file(run: str):
    """Blind benchmark labels go straight to the exam store (outside the repo)."""
    from src.evaluation import holdout
    if not (run.startswith("benchmark/") or run.startswith("labelsets/")):
        raise ValueError("intake is only for prediction-blind label sets")
    return holdout.label_intake_file(run)


def labelset_compare(run: str, calls: dict) -> dict:
    from src.evaluation import holdout
    return holdout.labelset_compare(run, calls)
