"""Run one planned iteration end to end and record it. Decisions are mechanical (kill_switch)."""
from __future__ import annotations

import json
import subprocess
import sys
import time

import matplotlib
import pandas as pd
import yaml

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.evaluation.run import evaluate, gt_ready  # noqa: E402
from src.imagery.gsv import billable_requests_this_month, billable_requests_total  # noqa: E402
from src.pipeline.stages import effective_configs, run_stages  # noqa: E402
from src.sampling.corridor import load_corridor  # noqa: E402
from src.sampling.manifest import PANOS, load_manifest  # noqa: E402
from src.storage import postgis  # noqa: E402
from src.tracking import experiment as ex  # noqa: E402
from src.tracking.kill_switch import decide  # noqa: E402
from src.tracking.qa_map import write_qa_map  # noqa: E402
from src.utils.hashing import registered  # noqa: E402
from src.utils.io import CONFIG_DIR, EXPERIMENTS, REPO_ROOT, get_dotted, read_json, set_dotted  # noqa: E402

CORRIDOR = "montpelier_main"
AGENT_TAG = "AGENT-DECIDED, pending JC review"


class HardStop(RuntimeError):
    pass


class AwaitingJC(HardStop):
    """Not a kill-switch stop: the run pauses until JC records a decision."""


def _plan_doc() -> dict:
    with open(CONFIG_DIR / "iteration_plan.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def plan() -> dict:
    return _plan_doc()["iterations"]


def isolation_test() -> None:
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_isolation.py"], cwd=REPO_ROOT,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise HardStop("tests/test_isolation.py failed — no evaluation allowed:\n" + r.stdout[-2000:])


def _guards(iter_id: str, cfgs: dict) -> list[dict]:
    num = int(iter_id.split("_")[1])
    ks = cfgs["evaluation"]["kill_switch"]
    if num > ks["session_1_cap"]:
        raise HardStop(f"session cap {ks['session_1_cap']} reached")
    hist = ex.read_registry()
    done = [h["iter_id"] for h in hist]
    for h in hist:
        if "HARD_STOP" in str(h.get("kill_switch_verdict", "")):
            raise HardStop(f"{h['iter_id']} recorded a hard stop: {h['kill_switch_verdict']}")
    gate = (_plan_doc().get("gates") or {}).get(iter_id)
    if gate and gate.get("status") == "pending":
        raise AwaitingJC(f"{iter_id} gated on {gate['od']}: {gate['reason']} "
                         "(JC sets gates.%s.status in config/iteration_plan.yaml)" % iter_id)
    expected = [f"iter_{i:03d}" for i in range(1, num)]
    missing = [e for e in expected if e not in done]
    if missing:
        raise HardStop(f"order is fixed; missing earlier iterations {missing}")
    return [h for h in hist if h["iter_id"] != iter_id]


def _candidates(entry: dict, cfgs: dict) -> list[tuple[object, dict]]:
    k = entry["kind"]
    if k == "baseline":
        return [(None, cfgs)]
    if k == "set":
        return [(entry["value"], set_dotted(cfgs, entry["key"], entry["value"]))]
    if k == "sweep":
        return [(v, set_dotted(cfgs, entry["key"], v)) for v in entry["values"]]
    raise ValueError(k)


def _select(entry: dict, rows: list[dict], floor: float) -> int:
    if entry.get("kind") != "sweep":
        return 0
    rule = entry["select"]
    if rule == "max_recall_subject_to_precision_floor":
        # Pre-registered (iteration_plan.yaml): highest VAL luminaire recall with precision >= floor;
        # exact recall tie -> HIGHER threshold value (fewer FPs at equal recall).
        ok = [i for i, r in enumerate(rows) if (r["precision"] or 0) >= floor]
        pool = ok or list(range(len(rows)))   # none meet floor -> decision rejects on constraint
        return max(pool, key=lambda i: ((rows[i]["recall"] or 0), float(rows[i]["value"])))
    if rule == "max_f1":
        return max(range(len(rows)), key=lambda i: ((rows[i]["f1"] or 0), (rows[i]["recall"] or 0), -i))
    raise ValueError(rule)


def _predecessor(hist: list[dict]) -> tuple[str, dict] | tuple[None, None]:
    acc = [h for h in hist if str(h.get("accepted")).lower() == "true"]
    if not acc:
        return None, None
    pid = acc[-1]["iter_id"]
    return pid, read_json(EXPERIMENTS / pid / "metrics.json")["val"]


def _snapshot(iter_id, entry, cfgs, chosen_value, pred_id, man_hash, corridor_hash, gt_hashes, run_info) -> dict:
    d, g = cfgs["detection"], cfgs["geolocation"]
    s = cfgs["sampling"]
    models = [{"id": d["level_1"]["model_id"], "revision": d["level_1"]["revision"], "license": d["level_1"]["license"]}]
    if g["ground_plane"]["base_pixel"] == "sam2_mask_bottom":
        models.append({"id": d["level_2"]["segmenter_model_id"], "revision": d["level_2"]["segmenter_revision"],
                       "license": d["level_2"]["segmenter_license"]})
    return {
        "iter_id": iter_id, "date": ex.today(), "predecessor": pred_id, "change": entry["change"],
        "change_key": entry.get("key"), "change_value": chosen_value, "level": d["level"],
        "random_seed": d["random_seed"], "git_commit_sha": ex.git_sha(), "git_dirty_src_config": ex.git_dirty(),
        "config_versions": {k: cfgs[k]["version"] for k in ("sampling", "detection", "geolocation", "evaluation")},
        "accepted_overrides_before": _overrides(),
        "models": models,
        "hashes": {"corridor": corridor_hash, "manifest": man_hash, "ground_truth": gt_hashes},
        "sampling": {k: s["sampling"][k] for k in ("interval_m", "metadata_radius_m")} | {
            "heading_offsets_deg": s["images"]["heading_offsets_deg"], "fov_deg": s["images"]["fov_deg"],
            "pitch_deg": s["images"]["pitch_deg"], "size_px": s["images"]["size_px"]},
        "detection": {"pole_threshold": d["level_1"]["stage_1_pole"]["score_threshold"],
                      "pole_queries": d["level_1"]["stage_1_pole"]["queries"],
                      "nms_iou": d["level_1"]["stage_1_pole"]["nms_iou"],
                      "min_bbox_height_px": d["level_1"]["stage_1_pole"]["min_bbox_height_px"],
                      "luminaire_threshold": d["level_1"]["stage_2_luminaire"]["luminaire_threshold"],
                      "luminaire_queries": d["level_1"]["stage_2_luminaire"]["queries"],
                      "luminaire_crop": d["level_1"]["stage_2_luminaire"]["crop"]},
        "geolocation": {"method": g["method"], "camera_height_m": g["camera"]["height_m"],
                        "base_pixel": g["ground_plane"]["base_pixel"], "triangulation": g["triangulation"],
                        "triangulated_weight": g["dedup"]["triangulated_weight"]},
        "dedup": g["dedup"],
        "evaluation": {k: cfgs["evaluation"]["matching"][k] for k in ("match_radius_m", "corridor_buffer_m")},
        "run_info": run_info,
    }


def outputs_dir(iter_id: str):
    from src.utils.io import DATA_PROCESSED
    return DATA_PROCESSED / "iterations" / iter_id   # gitignored: GSV-derived coordinates


def save_outputs(iter_id: str, obs: pd.DataFrame, assets: pd.DataFrame) -> None:
    d = outputs_dir(iter_id)
    d.mkdir(parents=True, exist_ok=True)
    obs.to_parquet(d / "observations.parquet", index=False)
    assets.to_parquet(d / "assets.parquet", index=False)


def rebuild_qa_map(iter_id: str) -> str:
    """Re-render the QA map from saved outputs; for iterations saved before outputs were kept,
    recompute with the configs recorded in the iteration's snapshot (cached detections, no API calls)."""
    manifest, man_hash = load_manifest()
    panos = pd.read_parquet(PANOS)
    cfgs = effective_configs()
    line, _ = load_corridor(CORRIDOR, cfgs["sampling"])
    d = outputs_dir(iter_id)
    if (d / "assets.parquet").exists():
        obs, assets = pd.read_parquet(d / "observations.parquet"), pd.read_parquet(d / "assets.parquet")
    else:
        snap = yaml.safe_load((EXPERIMENTS / iter_id / "config_snapshot.yaml").read_text(encoding="utf-8"))
        from src.utils.io import load_all_configs
        c = load_all_configs()
        for o in snap.get("accepted_overrides_before") or []:
            c = set_dotted(c, o["key"], o["value"])
        if snap.get("change_key") and snap.get("change_value") is not None:
            c = set_dotted(c, snap["change_key"], snap["change_value"])
        obs, assets, _ = run_stages(c, manifest, man_hash, panos)
        rec = read_json(EXPERIMENTS / iter_id / "metrics.json")["run"]
        if (len(assets), int(assets.has_luminaire.sum())) != (rec["assets"], rec["assets_lit"]):
            raise RuntimeError("recomputed outputs do not match the recorded iteration; not rebuilding")
        save_outputs(iter_id, obs, assets)
    return write_qa_map(iter_id, assets, obs, manifest, panos, cfgs["sampling"]["crs"]["metric"], line)


def _overrides() -> list:
    with open(CONFIG_DIR / "accepted_overrides.yaml", encoding="utf-8") as f:
        return (yaml.safe_load(f) or {}).get("overrides") or []


def _accept_override(iter_id: str, key: str, value):
    ov = _overrides()
    ov = [o for o in ov if o.get("iter_id") != iter_id]
    ov.append({"iter_id": iter_id, "key": key, "value": value})
    with open(CONFIG_DIR / "accepted_overrides.yaml", "w", encoding="utf-8") as f:
        f.write("# Accepted iteration changes, applied in order on top of the base config/*.yaml.\n"
                "# Written only by src/pipeline/iterate.py after an ACCEPT decision.\n")
        yaml.safe_dump({"overrides": ov}, f, sort_keys=False)


def _fig(d, matches: pd.DataFrame, iter_id: str):
    v = matches[(matches.split == "VAL") & (matches.stage == "luminaire") & (matches.outcome == "TP")].distance_m
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.hist(v.dropna(), bins=20, range=(0, 10), color="#3070c0")
    ax.set_xlabel("localization error (m), VAL matched luminaires")
    ax.set_ylabel("count")
    ax.set_title(iter_id)
    fig.tight_layout()
    fig.savefig(d / "figures" / "error_hist.png", dpi=120)
    plt.close(fig)


def _fmt(x, nd=3):
    return "—" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def _notes(iter_id, entry, snap, metrics, decision, pred_id, pred_val, sweep_rows, run_info, evaluated) -> str:
    L = [f"# {iter_id} — {entry['change']}", "",
         f"**Date:** {snap['date']}", f"**Level:** {snap['level']}",
         f"**Change:** {entry['change']}" + (f" → chosen `{snap['change_value']}`" if entry['kind'] == 'sweep' else ""),
         f"**Hypothesis:** {HYPOTHESES.get(iter_id, '')}", ""]
    if not evaluated:
        L += ["## Result", "", "**NOT EVALUATED** — ground truth hashes not registered (overnight rule: stop after "
              "detection + geolocation + QA map).", "", "## Run", "", "```", json.dumps(run_info, indent=2), "```"]
        return "\n".join(L) + "\n"
    dv, vv = metrics["dev"], metrics["val"]
    pv = pred_val or {}

    def g(m, a, b):
        try:
            return m[a][b]
        except (KeyError, TypeError):
            return None

    def delta(a, b):
        return "—" if a is None or b is None else f"{a - b:+.3f}"

    rows = [("Luminaire recall", "luminaire", "recall"), ("Precision", "luminaire", "precision"),
            ("F1", "luminaire", "f1"), ("Median error (m)", "localization", "median_m"),
            ("P90 error (m)", "localization", "p90_m")]
    L += ["## Result", "", f"| Metric | {iter_id} DEV | {iter_id} VAL | Predecessor ({pred_id or '—'}) VAL | Change |",
          "|---|---|---|---|---|"]
    for name, a, b in rows:
        L.append(f"| {name} | {_fmt(g(dv, a, b))} | {_fmt(g(vv, a, b))} | {_fmt(g(pv, a, b))} | {delta(g(vv, a, b), g(pv, a, b))} |")
    L.append(f"| Images / API calls | {run_info['images_used']} | | | {run_info['api_calls_this_run']} this run |")
    L += ["", "Recall at 3 / 5 / 10 / 15 m (sensitivity, not used for decision): " +
          " / ".join(_fmt(vv['sensitivity_recall_by_radius'].get(str(r))) for r in (3, 5, 10, 15)),
          "", f"VAL recall excluding `gsv_visual` GT points: {_fmt(vv['luminaire_recall_excl_gsv_visual'])} "
          f"({vv['gt_gsv_visual_count']} gsv_visual points)",
          f"Pole stage VAL: recall {_fmt(vv['pole']['recall'])}, precision {_fmt(vv['pole']['precision'])}",
          f"FN diagnostics: detected-not-lit {vv['fn_diagnostics']['fn_detected_not_lit']}, "
          f"mislocated (R–2R) {vv['fn_diagnostics']['fn_mislocated']}", ""]
    if sweep_rows:
        L += ["### Sweep", "", f"| {entry['key'].split('.')[-1]} | recall | precision | F1 | median m |", "|---|---|---|---|---|"]
        for r in sweep_rows:
            L.append(f"| {r['value']} | {_fmt(r['recall'])} | {_fmt(r['precision'])} | {_fmt(r['f1'])} | {_fmt(r['median_m'])} |")
        L.append(f"\nSelection rule: `{entry['select']}` → `{snap['change_value']}`\n")
    L += ["## Decision", "", f"**{'ACCEPTED' if decision['accepted'] else 'REJECTED'}** ({decision['verdict']}) — "
          + "; ".join(decision["reasons"]) + f". {AGENT_TAG}.", ""]
    if decision["hard_stop"]:
        L += [f"**HARD STOP:** {decision['hard_stop']}", ""]
    L += ["## False negative review (individual)", "",
          f"Pending JC — review pack at `data/processed/fn_review/{iter_id}/` ({vv['luminaire']['fn']} FNs). "
          "The agent did not open it.", "",
          "| gt_id | cause | pano distance (m) | capture date | note |", "|---|---|---|---|---|", "",
          "## False positive review (aggregate)", "", "| category | count | note |", "|---|---|---|"]
    for k, v in vv["fp_categories"].items():
        L.append(f"| {k} | {v} | {'automatic' if k != 'pending_review' else 'needs visual review (QA map)'} |")
    L += ["", "## Observations", "", "```", json.dumps(run_info, indent=2), "```", "",
          "## Next change suggested by this review", "", "Per runbook table (order fixed); JC may reorder on audit."]
    return "\n".join(L) + "\n"


HYPOTHESES = {
    "iter_001": "Reference. Zero-shot OWLv2 finds most poles; ground-plane range gives a first localization read.",
    "iter_002": "Ground-plane range fails on slopes/curbs; intersecting bearings from several panos removes the "
                "camera-height and flat-ground assumptions, cutting median error.",
    "iter_003": "The default luminaire threshold was not calibrated; lowering it trades precision (above floor) for recall.",
    "iter_004": "bbox bottom is a loose estimate of the base pixel; a SAM 2 mask bottom is tighter, reducing single-view range error.",
    "iter_005": "eps 5 m may merge close neighbours or split one pole; the F1-optimal eps balances duplicates vs merges.",
}


def run_iteration(iter_id: str, use_db: bool = True) -> dict:
    t0 = time.time()
    entry = plan()[iter_id]
    cfgs = effective_configs()
    hist = _guards(iter_id, cfgs)
    num = int(iter_id.split("_")[1])
    manifest, man_hash = load_manifest()
    panos = pd.read_parquet(PANOS)
    line, corridor_hash = load_corridor(CORRIDOR, cfgs["sampling"])
    calls0 = billable_requests_total()
    ready = gt_ready(cfgs["evaluation"])
    evaluated = all(ready.values())
    d = ex.iter_dir(iter_id)
    pred_id, pred_val = _predecessor(hist)

    if not evaluated and num > 1:
        raise HardStop("no GT registered — overnight rule: stop after iter_001 detection + geolocation + QA map")
    if evaluated:
        isolation_test()

    sweep_rows, results = [], []
    for value, c in _candidates(entry, cfgs):
        obs, assets, info = run_stages(c, manifest, man_hash, panos)
        res = {"value": value, "cfgs": c, "obs": obs, "assets": assets, "info": info}
        if evaluated:
            m, _, _ = evaluate(iter_id, assets, line, c)
            v = m["VAL"]
            sweep_rows.append({"value": value, "recall": v["luminaire"]["recall"], "precision": v["luminaire"]["precision"],
                               "f1": v["luminaire"]["f1"], "median_m": v["localization"]["median_m"]})
        results.append(res)
    k = _select(entry, sweep_rows, cfgs["evaluation"]["constraints"]["precision_floor"]) if evaluated else 0
    ch = results[k]
    c, obs, assets = ch["cfgs"], ch["obs"], ch["assets"]

    run_info = {**ch["info"], "images_used": len(manifest), "api_calls_this_run": billable_requests_total() - calls0,
                "api_calls_cumulative_month": billable_requests_this_month(), "runtime_s": None,
                "gpu": _gpu(), "gt_registered": ready}
    save_outputs(iter_id, obs, assets)
    qa = write_qa_map(iter_id, assets, obs, manifest, panos, c["sampling"]["crs"]["metric"], line)
    run_info["qa_map"] = str(qa).replace(str(REPO_ROOT), ".")

    asset_ids = {}
    if use_db:
        postgis.write_panos_images(panos, manifest)   # idempotent (ON CONFLICT DO NOTHING); FK parents first
        asset_ids = postgis.write_iteration(iter_id, obs, assets, c["sampling"]["crs"]["metric"])
    run_info["postgis"] = "written" if use_db else "skipped (--no-db; logged)"

    metrics_out = {"iter_id": iter_id, "random_seed": c["detection"]["random_seed"], "benchmark": None}
    gt_hashes = {s: registered("ground_truth", c["evaluation"]["ground_truth"]["files"][s]) for s in ("DEV", "VAL")}
    if evaluated:
        m, matches, gt_hashes = evaluate(iter_id, assets, line, c, panos, manifest, fn_pack=True)
        metrics_out |= {"dev": m["DEV"], "val": m["VAL"]}
        if use_db:
            from src.evaluation.store import write_eval_matches
            write_eval_matches(iter_id, matches, asset_ids)
        _fig(d, matches, iter_id)
        decision = decide(num, entry["target"], m["VAL"], pred_val, hist, c["evaluation"])
        metrics_out["diagnostics"] = decision["checks"] | {"benchmark_gap": None}
        if sweep_rows:
            metrics_out["sweep"] = sweep_rows
    else:
        decision = {"accepted": False, "verdict": "NOT_EVALUATED", "reasons": ["GT not registered"], "checks": {},
                    "hard_stop": None, "miss": False, "recall_delta": None, "median_delta_m": None}
    run_info["runtime_s"] = round(time.time() - t0, 1)
    metrics_out["run"] = run_info

    snap = _snapshot(iter_id, entry, c, ch["value"], pred_id, man_hash, corridor_hash, gt_hashes, run_info)
    snap["decision"] = f"{decision['verdict']} — {AGENT_TAG}"
    ex.snapshot(d, snap)
    ex.write_metrics(d, metrics_out)
    ex.freeze_requirements(d)
    (d / "notes.md").write_text(_notes(iter_id, entry, snap, metrics_out, decision, pred_id, pred_val,
                                       sweep_rows, run_info, evaluated), encoding="utf-8")

    if decision["accepted"] and entry["kind"] != "baseline":
        _accept_override(iter_id, entry["key"], ch["value"])

    v = metrics_out.get("val", {})
    verdict = decision["verdict"] + (f" HARD_STOP:{decision['hard_stop']}" if decision["hard_stop"] else "")
    ex.append_registry({
        "iter_id": iter_id, "date": snap["date"], "level": snap["level"], "model": snap["models"][0]["id"],
        "change_description": entry["change"], "hypothesis": HYPOTHESES.get(iter_id, ""),
        "split_evaluated": "DEV,VAL" if evaluated else "none",
        "luminaire_recall": _g(v, "luminaire", "recall"), "precision": _g(v, "luminaire", "precision"),
        "f1": _g(v, "luminaire", "f1"), "loc_median_m": _g(v, "localization", "median_m"),
        "loc_p90_m": _g(v, "localization", "p90_m"), "recall_delta": decision["recall_delta"],
        "median_delta_m": decision["median_delta_m"], "images_used": len(manifest),
        "api_calls_total": billable_requests_total(), "benchmark_set_used": "", "benchmark_recall": "",
        "accepted": decision["accepted"] if evaluated else "", "kill_switch_verdict": verdict,
        "notes": AGENT_TAG,
    })
    ex.append_log(
        f"## {iter_id} — {snap['date']}\n\n- **Change:** {entry['change']}"
        + (f" (chosen `{ch['value']}`)" if entry["kind"] == "sweep" else "")
        + f"\n- **Hypothesis:** {HYPOTHESES.get(iter_id, '')}\n"
        f"- **Result (VAL):** recall {_fmt(_g(v, 'luminaire', 'recall'))}, precision {_fmt(_g(v, 'luminaire', 'precision'))}, "
        f"median {_fmt(_g(v, 'localization', 'median_m'), 2)} m, P90 {_fmt(_g(v, 'localization', 'p90_m'), 2)} m\n"
        f"- **Decision:** {verdict} — {'; '.join(decision['reasons'])}. {AGENT_TAG}.\n"
        f"- **Seed / manifest / git:** {snap['random_seed']} / {man_hash[:12]} / {snap['git_commit_sha'][:10]}\n")
    return {"iter_id": iter_id, "decision": decision, "metrics": metrics_out, "evaluated": evaluated}


def _g(m, a, b):
    try:
        return m[a][b]
    except (KeyError, TypeError):
        return None


def _gpu() -> str:
    try:
        import torch
        return torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
    except Exception:
        return "unknown"


__all__ = ["run_iteration", "HardStop", "get_dotted"]
