"""Provisional overnight chain (config/overnight_chain.yaml): one change per step, mechanical proxy decisions.

Proxy metrics only (no ground truth exists yet):
- light: JC's audit labels from the review tool, propagated to each step's assets by sighting
  (same image_id, pole box IoU >= 0.7). Precision = accepted / labelled-lit; recall = JC-accepted
  lights still called lit / all JC-accepted lights.
- poles / position: GMP agreement (GMP is a pipeline prior, OD-010, not GT).
No API calls; nothing is written to registry.csv or accepted_overrides.yaml.
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import yaml

from src.imagery.gsv import billable_requests_total
from src.priors import gmp, verify
from src.review.server import latest_decisions
from src.sampling.corridor import load_corridor
from src.sampling.manifest import PANOS, load_manifest
from src.pipeline.stages import effective_configs, run_stages
from src.tracking.experiment import git_sha
from src.utils.io import CONFIG_DIR, DATA_PROCESSED, EXPERIMENTS, set_dotted, write_json

LABEL_RUN = "explore_001/C5_gmp_verifier"
LABEL_OF = {"accept": "light", "no_light": "no_light", "not_pole": "not_pole"}


def _iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u > 0 else 0.0


def labelled_sightings(frozen: list | None = None) -> pd.DataFrame:
    """One row per sighting of a reviewed pole: image_id, box, label, source asset.
    `frozen`: [(asset_key, decision), ...] from a chain's label snapshot (used instead of live decisions)."""
    dec = ({(LABEL_RUN, int(k)): {"decision": v} for k, v in frozen} if frozen is not None
           else latest_decisions(LABEL_RUN))
    a = pd.read_parquet(DATA_PROCESSED / LABEL_RUN / "assets.parquet").set_index("asset_key")
    o = pd.read_parquet(DATA_PROCESSED / LABEL_RUN / "observations.parquet").set_index("obs_id")
    rows = []
    for (_, key), d in dec.items():
        lab = LABEL_OF.get(d["decision"])
        if lab is None or key not in a.index:
            continue
        for m in a.loc[key, "member_obs"]:
            if m in o.index:
                r = o.loc[m]
                rows.append({"image_id": int(r.image_id), "box": (r.x0, r.y0, r.x1, r.y1), "label": lab, "src": int(key)})
    return pd.DataFrame(rows)


def proxy_light(assets: pd.DataFrame, obs: pd.DataFrame, L: pd.DataFrame) -> dict:
    by_img = {k: g for k, g in L.groupby("image_id")}
    ob = obs.set_index("obs_id")
    lit_labels, kept_light_src, labelled_lit = [], set(), 0
    for a in assets.itertuples():
        labs, srcs = [], []
        for m in a.member_obs:
            if m not in ob.index:
                continue
            r = ob.loc[m]
            g = by_img.get(int(r.image_id))
            if g is None:
                continue
            box = (r.x0, r.y0, r.x1, r.y1)
            for lr in g.itertuples():
                if _iou(box, lr.box) >= 0.7:
                    labs.append(lr.label); srcs.append(lr.src)
        if not labs or not a.has_luminaire:
            continue
        maj = pd.Series(labs).mode().iloc[0]
        labelled_lit += 1
        lit_labels.append(maj)
        kept_light_src |= {s for s, l in zip(srcs, labs) if l == "light"}
    n_light = L[L.label == "light"].src.nunique()
    tp = sum(1 for l in lit_labels if l == "light")
    prec = tp / labelled_lit if labelled_lit else None
    rec = len(kept_light_src) / n_light if n_light else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else 0.0
    return {"labelled_lit": labelled_lit, "labelled_lit_accept": tp,
            "labelled_lit_no_light": lit_labels.count("no_light"), "labelled_lit_not_pole": lit_labels.count("not_pole"),
            "precision": round(prec, 3) if prec is not None else None, "recall": round(rec, 3) if rec is not None else None,
            "f1": round(f1, 3), "lights_kept": len(kept_light_src), "lights_total": int(n_light),
            "lit_unlabelled": int(assets.has_luminaire.sum()) - labelled_lit}


def measure(cfg, manifest, man_hash, panos, G, L) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    obs, assets, info = run_stages(cfg, manifest, man_hash, panos)
    ag = verify.agreement(assets, G, 10.0)
    m = {"assets": len(assets), "assets_lit": info["assets_lit"], "gmp_coverage": ag["gmp_coverage"],
         "gmp_median_m": ag["match_dist_median_m"], "assets_per_gmp_pole": ag["assets_per_gmp_pole"],
         "assets_beyond_15m_of_gmp": ag["assets_beyond_15m_of_any_gmp"], "light": proxy_light(assets, obs, L)}
    if "gmp_status" in assets:
        m["gmp_status"] = assets.gmp_status.value_counts().to_dict()
    return m, obs, assets


def decide(kind: str, rules: dict, cur: dict, prev: dict) -> tuple[bool, list[str]]:
    r = rules[kind]
    reasons, ok = [], True
    lost = prev["light"]["lights_kept"] - cur["light"]["lights_kept"]
    cov_drop = (prev["gmp_coverage"] or 0) - (cur["gmp_coverage"] or 0)
    if lost > r["max_lights_lost"]:
        ok = False; reasons.append(f"lost {lost} JC-accepted lights (max {r['max_lights_lost']})")
    if cov_drop > r["max_gmp_coverage_drop"] + 1e-9:
        ok = False; reasons.append(f"GMP coverage dropped {cov_drop:.3f} (max {r['max_gmp_coverage_drop']})")
    if kind == "light_step":
        gain = cur["light"]["f1"] - prev["light"]["f1"]
        reasons.append(f"proxy F1 {prev['light']['f1']:.3f} -> {cur['light']['f1']:.3f} ({gain:+.3f}, need >= {r['min_f1_gain']})")
        ok = ok and gain >= r["min_f1_gain"] - 1e-9
    elif kind == "localization_step":
        gain = (prev["gmp_median_m"] or 0) - (cur["gmp_median_m"] or 0)
        reasons.append(f"GMP median {prev['gmp_median_m']} -> {cur['gmp_median_m']} m ({gain:+.2f}, need >= {r['min_gmp_median_gain_m']})")
        ok = ok and gain >= r["min_gmp_median_gain_m"] - 1e-9
    else:
        reasons.append("JC design decision; applied unless a guard fails")
    return ok, reasons


def _requests_for(manifest: pd.DataFrame, since: float) -> int:
    """Billable ledger entries, made after `since`, for images in this chain's manifest. Other corridors'
    downloads running in parallel (e.g. Barre St) are not this chain's calls."""
    import datetime as dt
    from src.imagery.gsv import LEDGER
    if not LEDGER.exists():
        return 0
    names = {p.replace("\\", "/").split("/")[-1] for p in manifest.local_path}
    t0 = dt.datetime.fromtimestamp(since, dt.timezone.utc).isoformat()
    n = 0
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("billable") and r["ts"] >= t0 and r.get("file") in names:
            n += 1
    return n


def run() -> dict:
    spec = yaml.safe_load((CONFIG_DIR / "overnight_chain.yaml").read_text(encoding="utf-8"))
    cid = spec["id"]
    out_dir, exp_dir = DATA_PROCESSED / cid, EXPERIMENTS / cid
    cfg = effective_configs()
    manifest, man_hash = load_manifest()
    panos = pd.read_parquet(PANOS)
    G = gmp.load_poles(cfg["sampling"]["crs"]["metric"])
    # Freeze the labels (JC may keep reviewing): asset keys + labels only, no coordinates. A resumed chain
    # always reuses its own snapshot, so later reviews never change an in-progress chain.
    from src.utils.hashing import sha256_bytes
    snap_f = out_dir / "labels_snapshot.json"
    if snap_f.exists():
        snap_b = snap_f.read_bytes()
    else:
        snap_b = json.dumps(sorted((int(k), d["decision"]) for (_, k), d in latest_decisions(LABEL_RUN).items())).encode()
        out_dir.mkdir(parents=True, exist_ok=True)
        snap_f.write_bytes(snap_b)
    L = labelled_sightings([tuple(x) for x in json.loads(snap_b)])
    calls0, t0 = billable_requests_total(), time.time()
    log = {"chain": cid, "git_sha": git_sha(), "manifest": man_hash, "labels": {
        "run": LABEL_RUN, "sightings": len(L), "by_label": L.drop_duplicates("src").label.value_counts().to_dict(),
        "snapshot_sha256": sha256_bytes(snap_b), "decisions_in_snapshot": len(json.loads(snap_b))},
        "steps": []}

    def save(name, obs, assets):
        d = out_dir / name; d.mkdir(parents=True, exist_ok=True)
        obs.to_parquet(d / "observations.parquet", index=False); assets.to_parquet(d / "assets.parquet", index=False)

    ck = exp_dir / "chain.json"
    done = {}
    if ck.exists():
        old_log = json.loads(ck.read_text(encoding="utf-8"))
        if old_log["labels"].get("snapshot_sha256") != log["labels"]["snapshot_sha256"]:
            raise RuntimeError("label snapshot differs from the checkpoint; refusing to mix label sets")
        log["steps"] = old_log["steps"]
        log["resumed"] = log.get("resumed", 0) + 1
        done = {s["step"]: s for s in log["steps"]}
    if "S0_baseline" in done:
        prev = done["S0_baseline"]["metrics"]
    else:
        prev, obs, assets = measure(cfg, manifest, man_hash, panos, G, L)
        save("S0_baseline", obs, assets)
        log["steps"].append({"step": "S0_baseline", "change": "iter_001 config", "metrics": prev, "accepted": True})
        print(json.dumps(log["steps"][-1]), flush=True)
    for name, st in spec["steps"].items():
        if name in done:                    # resume: replay the recorded decision, don't recompute
            if done[name]["accepted"]:
                cfg = set_dotted(cfg, st["key"], done[name]["value"])
                prev = done[name]["metrics"]
            continue
        t = time.time()
        if "sweep" in st:
            trials, best = [], None          # keep only the best trial's outputs in memory
            for v in st["sweep"]:
                m, o, a = measure(set_dotted(cfg, st["key"], v), manifest, man_hash, panos, G, L)
                trials.append((v, m))
                tie = v if st.get("select") == "max_proxy_f1" and "zoom" in st["key"] else -v   # zoom: tie -> higher
                if best is None or (m["light"]["f1"], tie) > (best[1]["light"]["f1"], best[4]):
                    best = (v, m, o, a, tie)
                del o, a
            value, cur, o, a, _ = best
            sweep = [{"value": v, "f1": m["light"]["f1"], "precision": m["light"]["precision"],
                      "recall": m["light"]["recall"]} for v, m in trials]
        else:
            value, sweep = st["value"], None
            cur, o, a = measure(set_dotted(cfg, st["key"], value), manifest, man_hash, panos, G, L)
        ok, reasons = decide(st["kind"], spec["proxy_rules"], cur, prev)
        save(name, o, a)
        rec = {"step": name, "change": f"{st['key']} = {value}", "value": value, "approved": st["approved"], "kind": st["kind"],
               "metrics": cur, "accepted": ok, "reasons": reasons, "sweep": sweep, "runtime_s": round(time.time() - t, 1)}
        log["steps"].append(rec)
        print(json.dumps(rec), flush=True)
        if ok:
            cfg = set_dotted(cfg, st["key"], value)
            prev = cur
        write_json(exp_dir / "chain.json", log)   # checkpoint after every step
    if _requests_for(manifest, since=t0):
        raise RuntimeError("images used by this chain were requested during the run — it must use the cache only")
    log["final_config_changes"] = [s["change"] for s in log["steps"][1:] if s["accepted"]]
    log["runtime_s"] = round(time.time() - t0, 1)
    write_json(exp_dir / "chain.json", log)
    _summary(exp_dir, log)
    return log


def _summary(d, log):
    L = [f"# {log['chain']} — provisional overnight chain", "",
         "One change per step, built on the last accepted step. Decided mechanically on **proxy** metrics fixed in "
         "`config/overnight_chain.yaml` before the run. **Not official iterations:** they re-run with ground truth and "
         "the CLAUDE.md kill switch when GT exists. Decisions: AGENT-DECIDED, pending JC review.", "",
         f"Labels: {log['labels']['by_label']} reviewed poles from `{log['labels']['run']}` (AUDIT set, OD-014 b assumed).", "",
         "| Step | Change | Decision | Light precision | Light recall (of JC-accepted) | Proxy F1 | Lit | Assets | GMP coverage | GMP median m | Assets / GMP pole |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in log["steps"]:
        m, li = s["metrics"], s["metrics"]["light"]
        dec = "baseline" if s["step"] == "S0_baseline" else ("**ACCEPT**" if s["accepted"] else "reject")
        L.append(f"| {s['step']} | `{s['change']}` | {dec} | {li['precision']} | {li['recall']} ({li['lights_kept']}/{li['lights_total']}) | "
                 f"{li['f1']} | {m['assets_lit']} | {m['assets']} | {m['gmp_coverage']} | {m['gmp_median_m']} | {m['assets_per_gmp_pole']} |")
    L += ["", "## Reasons", ""]
    for s in log["steps"][1:]:
        L.append(f"- **{s['step']}** ({s['approved']}): " + "; ".join(s["reasons"]))
        if s.get("sweep"):
            L.append("  - sweep: " + ", ".join(f"{x['value']} → F1 {x['f1']} (P {x['precision']}, R {x['recall']})" for x in s["sweep"]))
    L += ["", "## Accepted changes (final provisional config)", ""] + [f"- `{c}`" for c in log["final_config_changes"]]
    L += ["", "## Limits of the proxy", "",
          "- Light recall only counts the 27 lights JC accepted among poles C5 called lit. Lights on poles never called lit are invisible to it; review `lit_unlabelled` assets in the review tool.",
          "- GMP agreement says nothing about city-owned standards (not in GMP).",
          "- After the GMP verifier, GMP median distance is ~0 by construction and is not a localization measure."]
    (d / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
