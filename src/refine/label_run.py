"""Labeling round: pick targets (EXAM excluded), stage images, Codex labels, agreement on DECIDE, records.
Each stage is committed separately (protocol §6): label_NNN [task] / [result] / [guard]."""
from __future__ import annotations

import collections
import json
import subprocess
from pathlib import Path

import pandas as pd

from src.evaluation.run import holdout_agreement, holdout_membership
from src.refine.labeling import PROMPT, SCHEMA, label_batches, stage
from src.sampling.manifest import load_manifest
from src.sampling.zoom import load_zoom_manifest
from src.utils.git_guard import stage_approved
from src.utils.hashing import sha256_bytes, sha256_file
from src.utils.io import DATA_PROCESSED, EXPERIMENTS, REPO_ROOT, write_json

STATE = DATA_PROCESSED / "apply_chain_001" / "montpelier_main"
GATE_MIN_N = 30          # OD-017 gate (>= 0.90 agreement) is only judged on >= 30 decided DECIDE poles


def _commit(msg: str):
    stage_approved(REPO_ROOT, msg, ("experiments/",))
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=REPO_ROOT).returncode != 0:
        subprocess.run(["git", "commit", "-q", "-m", msg + "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"],
                       cwd=REPO_ROOT, check=True, capture_output=True)
        # Publication is manual after review; never push experiment records automatically.


def run(label_id: str, state_dir: Path = STATE, pilot: int | None = None, batch: int = 6) -> dict:
    exp = EXPERIMENTS / label_id
    work = DATA_PROCESSED / "refine" / label_id               # local only (images, Codex records)
    assets = pd.read_parquet(state_dir / "assets.parquet")
    obs = pd.read_parquet(state_dir / "observations.parquet")
    manifest, man_hash = load_manifest()
    zman, zhash = load_zoom_manifest("montpelier_main")
    side = holdout_membership(assets, obs)
    assets = assets.assign(_side=side)
    target = assets[assets._side != "EXAM"]                    # EXAM never reaches Codex
    if pilot:
        d = target[target._side == "DECIDE"].head(pilot // 2)
        t = target[target._side.isna()].head(pilot - len(d))
        target = pd.concat([d, t])
    # ---- task ----
    task = {"label_id": label_id, "state": str(state_dir.relative_to(REPO_ROOT)), "manifest": man_hash,
            "zoom_manifest": zhash, "targets": len(target),
            "targets_decide_blind": int((target._side == "DECIDE").sum()),
            "targets_unlabelled": int(target._side.isna().sum()),
            "exam_poles_excluded": int((assets._side == "EXAM").sum()),
            "batch_size": batch, "prompt_template_sha256": sha256_bytes(PROMPT.encode()),
            "schema_sha256": sha256_bytes(json.dumps(SCHEMA).encode()), "pilot": bool(pilot)}
    exp.mkdir(parents=True, exist_ok=True)
    write_json(exp / "task.json", task)
    (exp / "prompt_template.md").write_text(PROMPT, encoding="utf-8")
    _commit(f"{label_id} [task] Codex labeling: {task['targets']} poles "
            f"({task['targets_decide_blind']} DECIDE blind, {task['exam_poles_excluded']} EXAM excluded)")
    # ---- label ----
    polemap = stage(target.drop(columns="_side"), obs, manifest, zman, work / "stage")
    polemap.to_json(work / "polemap.json", orient="records")
    lab = label_batches(polemap, work / "stage", work / "codex", batch=batch)
    if lab.empty:
        raise RuntimeError("Codex returned no labels")
    lab = lab.merge(polemap[["pole", "asset_key"]], on="pole")
    lab.to_json(work / "labels.json", orient="records")
    calls = [json.loads((p / "call.json").read_text(encoding="utf-8")) for p in sorted((work / "codex").glob("batch_*"))
             if (p / "call.json").exists()]
    # ---- guard ----
    guard = {"calls": len(calls), "all_returncode_0": all(c["returncode"] == 0 for c in calls),
             "protected_refs": sorted({h for c in calls for h in c["guard_protected_refs"]}),
             "exam_poles_in_targets": int((target._side == "EXAM").sum()),
             "thread_ids": [c["thread_id"] for c in calls],
             "events_sha256": [c["events_sha256"] for c in calls]}
    guard["pass"] = guard["all_returncode_0"] and not guard["protected_refs"] and guard["exam_poles_in_targets"] == 0
    write_json(exp / "guard.json", guard)
    _commit(f"{label_id} [guard] {'PASS' if guard['pass'] else 'FAIL'}: {guard['calls']} Codex calls, "
            f"protected refs {guard['protected_refs'] or 'none'}")
    # ---- result ----
    ai = dict(zip(lab.asset_key.astype(int), lab.label))
    agree = holdout_agreement("DECIDE", {k: v for k, v in ai.items() if k in set(target[target._side == "DECIDE"].asset_key)},
                              assets.drop(columns="_side"), obs)
    res = {"label_id": label_id, "labels": len(lab), "by_label": dict(collections.Counter(lab.label)),
           "mean_confidence": round(float(lab.confidence.mean()), 3),
           "agreement_with_JC_on_DECIDE": agree,
           "training_gate": ("PASSED" if (agree["compared"] - agree["ai_unsure"]) >= GATE_MIN_N
                             and agree["light_vs_not_accuracy"] >= 0.90 else
                             "NOT PASSED" if (agree["compared"] - agree["ai_unsure"]) >= GATE_MIN_N else
                             f"NOT JUDGED (needs >= {GATE_MIN_N} decided DECIDE poles)"),
           "labels_file_sha256": sha256_file(work / "labels.json")}
    write_json(exp / "result.json", res)
    _commit(f"{label_id} [result] {res['labels']} labels {res['by_label']}; agreement with JC on DECIDE "
            f"{agree['light_vs_not_accuracy']} (n={agree['compared']}); training gate "
            f"{res['training_gate']}")
    return res
