"""JC's human labels as exam material (OD-016). The ONLY reader of $FTFLLP_HOLDOUT_DIR.

build():   once — merge JC's review decisions into one label per physical pole, split 200 m corridor
           blocks into DECIDE / EXAM, write exam_poles.json to the holdout dir, register its hash,
           and move the raw decision files there (out of the repo tree Codex works in).
score():   light-call precision / recall / F1 with Wilson 95% intervals on one split.
exclusion_mask(): which predicted poles touch an exam pole (never usable as AI training data).
Outputs carry metrics and counts only; never labels or coordinates.
"""
from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.hashing import register, sha256_file, verify
from src.utils.io import DATA_PROCESSED, REPO_ROOT

HOLDOUT_ENV = "FTFLLP_HOLDOUT_DIR"
DEFAULT_DIR = REPO_ROOT.parent / "FTFLLP_HOLDOUT"
EXAM_FILE = "exam_poles.json"
BLOCK_M = 200.0
SEED = 42
MAP = {"no_light": "no_light", "not_pole": "not_pole", "unsure": "unsure", "has_light": "light"}


def holdout_dir() -> Path:
    d = Path(os.environ.get(HOLDOUT_ENV) or DEFAULT_DIR).resolve()
    if d == REPO_ROOT or REPO_ROOT in d.parents:
        raise RuntimeError(f"{HOLDOUT_ENV} must be outside the repo tree")
    return d


def _iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def build(decision_files: list[Path], line) -> dict:
    from shapely.geometry import Point
    recs = {}
    for f in decision_files:
        for ln in Path(f).read_text(encoding="utf-8").splitlines():
            r = json.loads(ln)
            recs[(r["run"], r["asset_key"])] = r          # latest entry per (run, asset) wins
    rows = []
    for (run, key), d in recs.items():
        if "barre" in run:                                 # exploration area: not exam material
            continue
        a = pd.read_parquet(DATA_PROCESSED / run / "assets.parquet").set_index("asset_key")
        o = pd.read_parquet(DATA_PROCESSED / run / "observations.parquet").set_index("obs_id")
        r = a.loc[key]
        lab = MAP.get(d["decision"]) or ("light" if d["predicted_has_luminaire"] else "no_light")
        sig = [[int(o.loc[m].image_id), [float(o.loc[m].x0), float(o.loc[m].y0), float(o.loc[m].x1), float(o.loc[m].y1)]]
               for m in r.member_obs if m in o.index]
        rows.append({"ts": d["ts"], "label": lab, "x": float(r.x), "y": float(r.y),
                     "s": float(line.project(Point(r.x, r.y))), "sig": sig})
    df = pd.DataFrame(rows)
    # merge decisions into physical poles: same pole if within 3 m or sharing a sighting (same image, IoU >= 0.7)
    n, parent = len(df), list(range(len(df)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            if (math.hypot(df.x[i] - df.x[j], df.y[i] - df.y[j]) <= 3.0 or
                    any(a == b and _iou(p, q) >= 0.7 for a, p in df.sig[i] for b, q in df.sig[j])):
                parent[find(i)] = find(j)
    df["pole"] = [find(i) for i in range(n)]
    poles, conflicts = [], 0
    for _, g in df.sort_values("ts").groupby("pole"):
        labs = set(g.label) - {"unsure"}
        conflicts += len(labs) > 1
        final = g[g.label != "unsure"].label.iloc[-1] if labs else "unsure"   # later decision wins
        sig = {(s[0], tuple(s[1])) for ss in g.sig for s in ss}
        poles.append({"label": final, "x": float(g.x.mean()), "y": float(g.y.mean()), "s": float(g.s.mean()),
                      "sightings": [[i, list(b)] for i, b in sorted(sig)]})
    P = pd.DataFrame(poles)
    P["block"] = (P.s // BLOCK_M).astype(int)
    # assign blocks to DECIDE / EXAM so each side gets ~half the lights (greedy, deterministic)
    lights = P[P.label == "light"].groupby("block").size()
    blocks = sorted(P.block.unique(), key=lambda b: (-lights.get(b, 0), (b * 7919 + SEED) % 101))
    side, tally = {}, {"DECIDE": [0, 0], "EXAM": [0, 0]}
    for b in blocks:
        t = min(tally, key=lambda k: (tally[k][0], tally[k][1]))
        side[b] = t
        tally[t][0] += int(lights.get(b, 0)); tally[t][1] += int((P.block == b).sum())
    P["split"] = P.block.map(side)
    P.insert(0, "pole_id", [f"H{i:03d}" for i in range(len(P))])
    d = holdout_dir()
    d.mkdir(parents=True, exist_ok=True)
    out = d / EXAM_FILE
    out.write_text(json.dumps(P.to_dict("records")), encoding="utf-8")
    register("holdout", EXAM_FILE, sha256_file(out))
    for f in decision_files:                                   # raw labels leave the repo tree
        f = Path(f)
        if f.exists() and REPO_ROOT in f.resolve().parents:
            dest = d / "raw" / f.parent.name / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), dest)
    summ = P.groupby(["split", "label"]).size().unstack(fill_value=0).to_dict("index")
    return {"poles": len(P), "conflicts_resolved_latest_wins": int(conflicts), "blocks": int(P.block.nunique()),
            "by_split": summ}


def load(split: str | None = None) -> pd.DataFrame:
    f = holdout_dir() / EXAM_FILE
    verify("holdout", EXAM_FILE, f)
    P = pd.DataFrame(json.loads(f.read_text(encoding="utf-8")))
    return P if split is None else P[P.split == split].reset_index(drop=True)


def _match(P: pd.DataFrame, assets: pd.DataFrame, obs: pd.DataFrame) -> list[int | None]:
    from src.utils.polematch import match          # one matching rule for exam and dev scoring
    return match(P, assets, obs)


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    from src.utils.polematch import wilson as w
    return w(k, n, z)


def score(split: str, assets: pd.DataFrame, obs: pd.DataFrame) -> dict:
    from src.utils.polematch import light_metrics
    m = light_metrics(load(split), assets, obs)
    m.pop("_hit"); m.pop("_called")
    m["unmatched_exam_poles"] = m.pop("unmatched")
    return {"split": split, **m}


def exclusion_mask(assets: pd.DataFrame, obs: pd.DataFrame) -> np.ndarray:
    """True for predicted poles that touch ANY exam pole: never usable as training data or AI-label targets."""
    P = load()
    keys = {h for h in _match(P, assets, obs) if h is not None}
    xy = P[["x", "y"]].to_numpy()
    near = np.array([np.hypot(xy[:, 0] - a.x, xy[:, 1] - a.y).min() <= 3.0 for a in assets.itertuples()]) if len(assets) else np.array([], bool)
    return assets.asset_key.astype(int).isin(keys).to_numpy() | near


def membership(assets: pd.DataFrame, obs: pd.DataFrame) -> list[str | None]:
    """Per predicted pole: 'DECIDE' / 'EXAM' if it touches an exam pole of that split, else None.
    Membership only (no labels): lets the refinement loop keep EXAM out of Codex and training."""
    P = load()
    hit = _match(P, assets, obs)
    side = {}
    for h, s in zip(hit, P.split):
        if h is not None:
            side[h] = "EXAM" if side.get(h) == "EXAM" or s == "EXAM" else s
    xy = P[["x", "y"]].to_numpy()
    out = []
    for a in assets.itertuples():
        s = side.get(int(a.asset_key))
        if s is None and len(xy):
            d = np.hypot(xy[:, 0] - a.x, xy[:, 1] - a.y)
            if d.min() <= 3.0:
                s = P.split.iloc[int(d.argmin())]
        out.append(s)
    return out


def agreement(split: str, ai_labels: dict[int, str], assets: pd.DataFrame, obs: pd.DataFrame) -> dict:
    """How often an AI labeler agrees with JC on one split (counts only; no per-pole labels returned).
    ai_labels: asset_key -> light / no_light / not_pole / unsure."""
    P = load(split)
    P = P[P.label != "unsure"].reset_index(drop=True)
    hit = _match(P, assets, obs)
    pairs = [(h_lab, ai_labels.get(k)) for h_lab, k in zip(P.label, hit) if k is not None and ai_labels.get(k)]
    decided = [(h, a) for h, a in pairs if a != "unsure"]
    lit_h = [h == "light" for h, _ in decided]
    lit_a = [a == "light" for _, a in decided]
    agree_bin = sum(x == y for x, y in zip(lit_h, lit_a))
    tp = sum(x and y for x, y in zip(lit_h, lit_a)); fp = sum(y and not x for x, y in zip(lit_h, lit_a))
    fn = sum(x and not y for x, y in zip(lit_h, lit_a))
    return {"split": split, "compared": len(pairs), "ai_unsure": len(pairs) - len(decided),
            "light_vs_not_accuracy": round(agree_bin / len(decided), 4) if decided else None,
            "accuracy_ci95": wilson(agree_bin, len(decided)) if decided else None,
            "three_way_accuracy": round(sum(h == a for h, a in decided) / len(decided), 4) if decided else None,
            "ai_light_precision": round(tp / (tp + fp), 4) if tp + fp else None,
            "ai_light_recall": round(tp / (tp + fn), 4) if tp + fn else None}


def protected_pattern() -> str:
    """Regex of protected locations (exam, GT, raw review labels). Owned here so no other module names them;
    the Codex guard scans event logs with it."""
    import re
    from src.evaluation.ground_truth import GT_ENV     # GT variable name stays owned by ground_truth.py
    parts = [p for p in str(holdout_dir()).replace("\\", "/").split("/") if p]
    dir_rx = r"[/\\]+".join(re.escape(p) for p in parts)
    return "|".join([re.escape(HOLDOUT_ENV), re.escape(GT_ENV), re.escape(DEFAULT_DIR.name), re.escape(EXAM_FILE),
                     r"decisions\.jsonl", r"labels_snapshot", dir_rx])


def label_intake_file(run: str) -> Path:
    """Where prediction-blind benchmark labels are written as JC makes them: inside the exam store,
    never inside the repo tree (OD-020). The review server gets this path through src.evaluation.run."""
    d = holdout_dir() / "intake"
    d.mkdir(parents=True, exist_ok=True)
    return d / (run.replace("/", "__") + ".jsonl")


def labelset_compare(run: str, calls: dict) -> dict:
    """Compare an analyst's calls (gmp_id -> light/no_light/skip) with JC's blind labels for a label set.
    Returns counts and the gmp_ids of disagreements (IDs only)."""
    import json as _json
    f = label_intake_file(run)
    jc = {}
    if f.exists():
        for ln in f.read_text(encoding="utf-8").splitlines():
            r = _json.loads(ln)
            jc[int(r["asset_key"])] = {"has_light": "light", "no_light": "no_light", "skip": "skip"}.get(r["decision"], "skip")
    keys = sorted(set(calls) | set(jc))
    conf, dis = {}, []
    for k in keys:
        a, b = calls.get(k, "missing"), jc.get(k, "unlabelled")
        conf[f"{a}|{b}"] = conf.get(f"{a}|{b}", 0) + 1
        if a in ("light", "no_light") and b in ("light", "no_light") and a != b:
            dis.append({"gmp_id": k, "claude": a, "jc": b})
    both = [k for k in keys if calls.get(k) in ("light", "no_light") and jc.get(k) in ("light", "no_light")]
    agree = sum(calls[k] == jc[k] for k in both)
    tp = sum(calls[k] == "light" and jc[k] == "light" for k in both)
    fp = sum(calls[k] == "light" and jc[k] == "no_light" for k in both)
    fn = sum(calls[k] == "no_light" and jc[k] == "light" for k in both)
    jc_counts = {v: sum(1 for x in jc.values() if x == v) for v in ("light", "no_light", "skip")}
    return {"jc_labelled": len(jc), "jc_counts": jc_counts, "both_judged": len(both), "agreement": agree,
            "agreement_rate": round(agree / len(both), 4) if both else None,
            "agreement_ci95": wilson(agree, len(both)) if both else None,
            "claude_light_precision_vs_jc": round(tp / (tp + fp), 4) if tp + fp else None,
            "claude_light_recall_vs_jc": round(tp / (tp + fn), 4) if tp + fn else None,
            "confusion_claude_by_jc": conf, "disagreements": dis}
