"""One refinement iteration ref_NNN (06_refinement_protocol.md §4, §6).

Stages, each committed on main: [task] -> [change] (Codex's code on branch ref/NNN) -> [guard] -> [run] -> [decision].
The [audit] stage is run by the orchestrator (a Claude subagent) and committed afterwards.
Codex works in a git worktree; data is shared through FTFLLP_DATA_ROOT. Codex sees DEV (its own labels) only.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

from src.evaluation.run import holdout_score
from src.priors import gmp, verify
from src.refine.codex_runner import run_codex
from src.utils.hashing import sha256_bytes
from src.utils.git_guard import stage_approved, validate_staged
from src.utils.io import DATA_PROCESSED, DATA_ROOT, EXPERIMENTS, REPO_ROOT, load_config, write_json

STATE_FILE = EXPERIMENTS / "refine_state.json"
WT_ROOT = REPO_ROOT.parent / "FTFLLP_worktrees"
PY = Path(sys.executable)
RULE = {"min_f1_gain": 0.01, "max_recall_drop": 0.02, "max_gmp_coverage_drop": 0.02}
ALLOWED = ("src/", "config/", "tests/")
FORBIDDEN = ("src/evaluation/", "tests/test_isolation.py", "tests/test_secrets.py", "config/evaluation.yaml",
             "data/", "docs/", "experiments/", ".gitignore", "CLAUDE.md")

TUNER_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["single_change", "variable", "before", "after", "hypothesis", "files_changed", "dev_before", "dev_after"],
    "properties": {
        "single_change": {"type": "string"}, "variable": {"type": "string"},
        "before": {"type": "string"}, "after": {"type": "string"}, "hypothesis": {"type": "string"},
        "files_changed": {"type": "array", "items": {"type": "string"}},
        "dev_before": {"type": "string"}, "dev_after": {"type": "string"}}}


def git(*a, cwd=REPO_ROOT, check=True) -> str:
    return subprocess.run(["git", *a], cwd=cwd, check=check, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout.strip()   # git emits UTF-8; not the Windows codepage


def commit(msg: str):
    stage_approved(REPO_ROOT, msg, ("experiments/", "config/"))
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=REPO_ROOT).returncode != 0:
        git("commit", "-q", "-m", msg + "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        # Publication is manual after review; never push experiment records automatically.


def state() -> dict:
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(s: dict):
    write_json(STATE_FILE, s)


def _env() -> dict:
    e = dict(os.environ)
    e["FTFLLP_DATA_ROOT"] = str(DATA_ROOT)
    e["PYTHONIOENCODING"] = "utf-8"
    return e


def task_prompt(n: int, dev: dict, history: list[dict]) -> str:
    fails = dev["failures"]
    lines = [f"- {f['dev_id']}: your label `{f['ai_label']}`, pipeline called it {'LIT' if f['called_lit'] else 'NOT lit'}"
             f"{'' if f['matched_pole'] else ' (no predicted pole matched)'}; images: " + ", ".join(f["images"])
             for f in fails[:40]]
    hist = "\n".join(f"- {h['ref']}: {h['change']} -> {h['decision']}" for h in history) or "- (none yet)"
    gfile = EXPERIMENTS / "refine_guidance.md"            # orchestrator guidance (committed => auditable)
    guidance = gfile.read_text(encoding="utf-8").strip() if gfile.exists() else ""
    from collections import Counter
    kinds = Counter(("missed light" if f["ai_label"] == "light" else f"called lit but you labeled it {f['ai_label']}")
                    for f in fails)
    breakdown = ", ".join(f"{v} {k}" for k, v in kinds.most_common()) or "none"
    return f"""You are refining a streetlight-inventory pipeline (Python, repo at the current directory) under a strict
methodology. Read `docs/technical/06_refinement_protocol.md` first. This is iteration ref_{n:03d}.

GOAL: improve the light call (does a detected pole carry a street light?) on the DEV set, which is YOUR OWN
earlier labels of poles. Current DEV: precision {dev['dev']['precision']}, recall {dev['dev']['recall']},
F1 {dev['dev']['f1']} (tp {dev['dev']['tp']}, fp {dev['dev']['fp']}, fn {dev['dev']['fn']}).

RULES (violations are rejected and count as a miss):
1. Make exactly ONE change: one config key, or one focused code change implementing one idea. No bundles.
2. Edit only under src/ (never src/evaluation/), config/ (never config/evaluation.yaml), or tests/ (never
   tests/test_isolation.py or tests/test_secrets.py). Do not edit docs/, experiments/, data/.
3. Only Apache-2.0 / MIT / BSD dependencies; do not install new packages unless that is your one change and the
   licence is stated.
4. Do not look for, open or infer any human labels, holdout, ground truth or exam files. Score only with
   `{PY} -m src.refine.devset eval` (runs the pipeline on the current code and prints DEV metrics + failures).
5. Keep `{PY} -m pytest -q` passing.
6. No API calls to Google (images are cached locally); do not change sampling of new imagery.
7. Submit only a change that IMPROVES DEV F1 over the current value. Try as many candidate ideas as you like on
   DEV (revert each one you discard), keep the single best. If nothing improves DEV, revert everything and reply
   with single_change "NONE" (that round counts as a miss).

Previous iterations (decided by the orchestrator on a hidden set; numbers not shown):
{hist}

ORCHESTRATOR GUIDANCE (from the decisions above, never from hidden-set numbers):
{guidance or "- none"}

DEV failure breakdown: {breakdown}.
Current DEV failures (first 40; open the images to see why):
{chr(10).join(lines)}

Pipeline facts: Stage 1 OWLv2 pole boxes; Stage 2 OWLv2 luminaire queries on a crop of the upper pole
(config detection.level_1.stage_2_luminaire); zoom images per pole exist (sampling.zoom, threshold null = off);
per-pole call = multi-view consensus (geolocation.dedup.has_luminaire_rule); accepted changes are in
config/accepted_overrides.yaml. Detection results are cached by config, so detection changes take a few minutes.

When done, reply with the JSON schema: what single change you made, the variable, before/after values,
hypothesis, files changed, and DEV metrics before/after from devset eval."""


def run_ref(n: int) -> dict:
    ref = f"ref_{n:03d}"
    exp = EXPERIMENTS / ref
    exp.mkdir(parents=True, exist_ok=True)
    work = DATA_PROCESSED / "refine" / ref
    st = state()
    # ---------------- task ----------------
    dev_before = json.loads((DATA_PROCESSED / "refine" / "dev_current.json").read_text(encoding="utf-8"))
    prompt = task_prompt(n, dev_before, st["history"])
    (exp / "codex_task.md").write_bytes(prompt.encode("utf-8"))   # exact bytes: file hash == recorded prompt_sha256
    write_json(exp / "task.json", {"ref": ref, "prompt_sha256": sha256_bytes(prompt.encode()), "base_commit": git("rev-parse", "HEAD"),
                                   "dev_before": dev_before["dev"], "rule": RULE})
    commit(f"{ref} [task] Codex tuning task (DEV F1 {dev_before['dev']['f1']}); prompt sha {sha256_bytes(prompt.encode())[:12]}")
    # ---------------- change (Codex in a worktree on branch ref/NNN) ----------------
    wt = WT_ROOT / ref
    if wt.exists():
        git("worktree", "remove", "--force", str(wt), check=False)
    git("branch", "-D", f"ref/{n:03d}", check=False)
    WT_ROOT.mkdir(parents=True, exist_ok=True)
    git("worktree", "add", "-q", "-b", f"ref/{n:03d}", str(wt), "HEAD")
    os.environ["FTFLLP_DATA_ROOT"] = str(DATA_ROOT)            # inherited by codex and its child processes
    # Windows: the 'elevated' sandbox needs an admin setup refresh that fails unattended (ref_002 attempt 1);
    # the unelevated sandbox works but cannot write outside the worktree, so the pipeline writes to a
    # git-ignored local processed dir in the worktree and reads shared images/caches (src/utils/io.py).
    os.environ["FTFLLP_PROCESSED_ROOT"] = str(wt / "data" / "processed_local")
    try:
        rec = run_codex(prompt, wt, work / "codex", schema=TUNER_SCHEMA, sandbox="workspace-write",
                        extra=["-c", 'windows.sandbox="unelevated"', "-c", "shell_environment_policy.inherit=all"],
                        timeout_s=5400)
    finally:
        os.environ.pop("FTFLLP_PROCESSED_ROOT", None)
    try:
        change = json.loads(rec["last_message"])
    except json.JSONDecodeError:
        change = {"single_change": "(no parseable reply)", "variable": "", "files_changed": []}
    stage_approved(wt, f"{ref} [change]", ALLOWED, FORBIDDEN, reject_other=True)
    changed = git("diff", "--cached", "--name-only", cwd=wt).splitlines()
    diff = git("diff", "--cached", cwd=wt)
    if changed:
        msg = f"{ref} [change] proposed Codex change"
        validate_staged(wt, msg, ALLOWED, FORBIDDEN)
        git("commit", "-q", "-m", msg, cwd=wt)
        # Do not publish candidate branches before validation or owner review.
    (exp / "diff.patch").write_text(diff, encoding="utf-8")
    write_json(exp / "change.json", {**change, "codex_thread": rec["thread_id"], "codex_events_sha256": rec["events_sha256"],
                                     "branch": f"ref/{n:03d}", "branch_commit": git("rev-parse", "HEAD", cwd=wt) if changed else None,
                                     "files_actually_changed": changed})
    commit(f"{ref} [change] {change.get('single_change','')[:120]} (branch ref/{n:03d}, {len(changed)} files)")
    # ---------------- guard ----------------
    t = subprocess.run([str(PY), "-m", "pytest", "-q"], cwd=wt, env=_env(), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    bad = [f for f in changed if f.startswith(FORBIDDEN) or not f.startswith(ALLOWED)]
    guard = {"codex_returncode_0": rec["returncode"] == 0, "protected_refs_in_codex_log": rec["guard_protected_refs"],
             "files_changed": changed, "forbidden_files": bad, "non_empty_change": bool(changed),
             "tests_pass": t.returncode == 0, "tests_tail": t.stdout.strip().splitlines()[-1:] if t.stdout else [],
             "tests_run_by": "orchestrator, outside Codex's sandbox (authoritative; Codex's in-sandbox count can differ "
                             "because the unelevated sandbox blocks pytest temp dirs)",
             "one_change_declared": bool(change.get("variable")),
             "one_change_reviewed_by_orchestrator": "PENDING"}
    guard["auto_pass"] = (guard["codex_returncode_0"] and not guard["protected_refs_in_codex_log"] and not bad
                          and guard["non_empty_change"] and guard["tests_pass"] and guard["one_change_declared"])
    write_json(exp / "guard.json", guard)
    commit(f"{ref} [guard] automatic checks {'PASS' if guard['auto_pass'] else 'FAIL'}; orchestrator diff review pending")
    return {"ref": ref, "worktree": str(wt), "guard": guard, "change": change}


def score_ref(n: int, orchestrator_ok: bool, review_note: str, protected_refs_false_positive: str | None = None) -> dict:
    """After the orchestrator reviewed diff.patch: run the branch, score DECIDE, decide, merge or not.

    protected_refs_false_positive: written evidence that every protected reference in the Codex log is
    a read of an allowed document's TEXT, not an access (None = no override; protected refs fail the guard)."""
    ref = f"ref_{n:03d}"
    exp = EXPERIMENTS / ref
    wt = WT_ROOT / ref
    st = state()
    guard = json.loads((exp / "guard.json").read_text(encoding="utf-8"))
    guard["one_change_reviewed_by_orchestrator"] = "PASS" if orchestrator_ok else "FAIL"
    guard["orchestrator_note"] = review_note
    if guard["protected_refs_in_codex_log"] and protected_refs_false_positive:
        guard["protected_refs_override"] = {"verdict": "FALSE POSITIVE (orchestrator-verified)",
                                            "evidence": protected_refs_false_positive}
        guard["auto_pass"] = (guard["codex_returncode_0"] and not guard["forbidden_files"] and guard["non_empty_change"]
                              and guard["tests_pass"] and guard["one_change_declared"])
    guard["pass"] = guard["auto_pass"] and orchestrator_ok
    write_json(exp / "guard.json", guard)
    commit(f"{ref} [guard] orchestrator review {'PASS' if orchestrator_ok else 'FAIL'}: {review_note[:120]}")
    if guard["pass"]:
        out = DATA_PROCESSED / "refine" / ref / "run"
        p = subprocess.run([str(PY), "-m", "src.refine.devset", "eval", "--out", str(out)], cwd=wt, env=_env(),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=7200)
        if p.returncode != 0:
            guard["pass"] = False
            guard["run_error"] = p.stderr[-2000:]
            write_json(exp / "guard.json", guard)
    if guard["pass"]:
        dev = json.loads(p.stdout)
        assets, obs = pd.read_parquet(out / "assets.parquet"), pd.read_parquet(out / "observations.parquet")
        dec = holdout_score("DECIDE", assets, obs)
        cov = verify.agreement(assets, gmp.load_poles(load_config("sampling")["crs"]["metric"]), 10.0)["gmp_coverage"]
        metrics = {"ref": ref, "dev": dev["dev"], "decide": dec, "gmp_coverage": cov,
                   "assets": dev["assets"], "assets_lit": dev["assets_lit"]}
        write_json(exp / "metrics.json", metrics)
        commit(f"{ref} [run] DECIDE P {dec['precision']} R {dec['recall']} F1 {dec['f1']}; DEV F1 {dev['dev']['f1']}")
        prev = st["current"]
        f1_gain = dec["f1"] - prev["decide"]["f1"]
        rec_drop = (prev["decide"]["recall"] or 0) - (dec["recall"] or 0)
        cov_drop = (prev["gmp_coverage"] or 0) - (cov or 0)
        ok = f1_gain >= RULE["min_f1_gain"] - 1e-9 and rec_drop <= RULE["max_recall_drop"] + 1e-9 and cov_drop <= RULE["max_gmp_coverage_drop"] + 1e-9
        verdict = "ACCEPT" if ok else "MISS"
        checks = [(f1_gain >= RULE["min_f1_gain"] - 1e-9,
                   f"DECIDE F1 {prev['decide']['f1']} -> {dec['f1']} ({f1_gain:+.4f}, need >= {RULE['min_f1_gain']})"),
                  (rec_drop <= RULE["max_recall_drop"] + 1e-9, f"recall drop {rec_drop:+.4f} (max {RULE['max_recall_drop']})"),
                  (cov_drop <= RULE["max_gmp_coverage_drop"] + 1e-9,
                   f"GMP coverage drop {cov_drop:+.4f} (max {RULE['max_gmp_coverage_drop']})")]
        # headline = first FAILING condition for a MISS (audit note ref_007), else the F1 line
        reasons = sorted((("FAIL: " if not passed else "pass: ") + txt for passed, txt in checks),
                         key=lambda r: (not r.startswith("FAIL") if not ok else 0))
    else:
        metrics, verdict, reasons, dev = None, "REJECTED_PROTOCOL", ["guard failed: " + json.dumps({k: v for k, v in guard.items() if k not in ('tests_tail',)})[:600]], None
    change = json.loads((exp / "change.json").read_text(encoding="utf-8"))
    st["history"].append({"ref": ref, "change": change.get("single_change", "")[:200], "decision": verdict})
    st["iterations_used"] += 1
    st["consecutive_misses"] = 0 if verdict == "ACCEPT" else st["consecutive_misses"] + 1
    if verdict == "ACCEPT":
        git("merge", "--no-ff", "-q", f"ref/{n:03d}", "-m", f"{ref} [decision] ACCEPT reviewed change\n\n"
            "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        st["current"] = {"ref": ref, "decide": metrics["decide"], "gmp_coverage": metrics["gmp_coverage"]}
        write_json(DATA_PROCESSED / "refine" / "dev_current.json", dev)
    target = st["current"]["decide"]
    goal = st.get("target", {"precision": 0.98, "recall": 0.98})      # phase 2: 0.90 / 0.90 (OD-019)
    st["stop"] = None
    if (target["precision"] or 0) >= goal["precision"] and (target["recall"] or 0) >= goal["recall"]:
        st["stop"] = f"TARGET_REACHED_ON_DECIDE ({goal['precision']}/{goal['recall']}; score EXAM)"
    elif st["iterations_used"] + 1 >= st.get("max_phase_iterations", 20):
        st["stop"] = "MAX_20_ITERATIONS"
    elif st["consecutive_misses"] >= 3:
        st["stop"] = "3_CONSECUTIVE_MISSES"
    used = 1 + st["iterations_used"]
    st["cap_accounting"] = (f"phase iterations used = 1 (iter_001) + refs (iterations_used). Cap 20 => refs stop at "
                            f"ref_020. Now: {used} used, {20 - used} remaining.")   # kept current (audit ref_008)
    save_state(st)
    (exp / "decision.md").write_text(
        f"# {ref} — {verdict}\n\n**Change ({change.get('author', 'Codex')}):** {change.get('single_change','')}\n\n**Variable:** {change.get('variable','')} "
        f"({change.get('before','')} → {change.get('after','')})\n\n**Hypothesis:** {change.get('hypothesis','')}\n\n"
        f"**Decision rule:** {RULE}\n\n" + "\n".join(f"- {r}" for r in reasons) +
        f"\n\n**State after:** current = {st['current']['ref']}; iterations used {st['iterations_used']}; "
        f"consecutive misses {st['consecutive_misses']}; stop = {st['stop']}\n\nAGENT-DECIDED (mechanical rule), pending JC review.\n",
        encoding="utf-8")
    record_registry(ref, verdict, metrics, change, reasons, st)
    commit(f"{ref} [decision] {verdict}: {reasons[0][:140]}")
    git("worktree", "remove", "--force", str(wt), check=False)
    return {"ref": ref, "verdict": verdict, "reasons": reasons, "metrics": metrics, "state": st}


def record_registry(ref: str, verdict: str, metrics: dict | None, change: dict, reasons: list[str], st: dict):
    """Registry row + iteration_log entry (CLAUDE.md Experiment Logging; audit note ref_002 (e))."""
    from src.tracking import experiment as ex
    d = (metrics or {}).get("decide") or {}
    ex.append_registry({
        "iter_id": ref, "date": ex.today(), "level": 1, "model": "OWLv2 base; change by " + change.get("author", "Codex"),
        "change_description": change.get("single_change", "")[:200], "hypothesis": change.get("hypothesis", "")[:200],
        "split_evaluated": "DECIDE (JC holdout)", "luminaire_recall": d.get("recall"), "precision": d.get("precision"),
        "f1": d.get("f1"), "accepted": verdict == "ACCEPT", "kill_switch_verdict": verdict,
        "images_used": 1092, "notes": "AGENT-DECIDED (06_refinement_protocol.md), pending JC review"})
    ex.append_log(f"## {ref} — {ex.today()} — {verdict}\n\n- **Change ({change.get('author', 'Codex')}):** {change.get('single_change','')}\n"
                  f"- **Variable:** {change.get('variable','')} ({change.get('before','')} → {change.get('after','')})\n"
                  f"- **DECIDE:** precision {d.get('precision')} {d.get('precision_ci95')}, recall {d.get('recall')} "
                  f"{d.get('recall_ci95')}, F1 {d.get('f1')}\n- **Rule:** " + "; ".join(reasons) +
                  f"\n- **State:** current {st['current']['ref']}, iterations used {st['iterations_used']}, "
                  f"consecutive misses {st['consecutive_misses']}, stop {st['stop']}\n- AGENT-DECIDED, pending JC review.\n")


def run_ref_directed(n: int, file: str, old: str, new: str, change: dict, directive: str) -> dict:
    """An iteration whose single change is directed by JC and implemented by the orchestrator (not Codex).
    Same stages, guard, decision rule and audit as a Codex iteration; the [change] commit names the author."""
    ref = f"ref_{n:03d}"
    exp = EXPERIMENTS / ref
    exp.mkdir(parents=True, exist_ok=True)
    task = f"DIRECTED ITERATION ({directive}). Single change, implemented by the orchestrator: {change['single_change']}"
    (exp / "codex_task.md").write_bytes(task.encode("utf-8"))
    write_json(exp / "task.json", {"ref": ref, "directed_by": directive, "author": "orchestrator (Claude Code)",
                                   "prompt_sha256": sha256_bytes(task.encode()), "base_commit": git("rev-parse", "HEAD"),
                                   "rule": RULE})
    commit(f"{ref} [task] directed change ({directive}): {change['single_change'][:120]}")
    wt = WT_ROOT / ref
    if wt.exists():
        git("worktree", "remove", "--force", str(wt), check=False)
    git("branch", "-D", f"ref/{n:03d}", check=False)
    WT_ROOT.mkdir(parents=True, exist_ok=True)
    git("worktree", "add", "-q", "-b", f"ref/{n:03d}", str(wt), "HEAD")
    f = wt / file
    txt = f.read_text(encoding="utf-8")
    if txt.count(old) != 1:
        raise RuntimeError(f"directed edit must match exactly once in {file}")
    f.write_bytes(txt.replace(old, new).encode("utf-8"))
    stage_approved(wt, f"{ref} [change]", ALLOWED, FORBIDDEN, reject_other=True)
    changed = git("diff", "--cached", "--name-only", cwd=wt).splitlines()
    diff = git("diff", "--cached", cwd=wt)
    msg = (f"{ref} [change] {change['single_change'][:150]}" + "\n\n" +
           f"Authored by the orchestrator on JC's directive ({directive})." + "\n\n" +
           "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    validate_staged(wt, msg, ALLOWED, FORBIDDEN)
    git("commit", "-q", "-m", msg, cwd=wt)
    # Publish only after manual review.
    (exp / "diff.patch").write_bytes(diff.encode("utf-8"))
    write_json(exp / "change.json", {**change, "author": "orchestrator (directed)", "directive": directive,
                                     "branch": f"ref/{n:03d}", "branch_commit": git("rev-parse", "HEAD", cwd=wt),
                                     "files_actually_changed": changed, "codex_thread": None})
    commit(f"{ref} [change] {change['single_change'][:120]} (branch ref/{n:03d}, orchestrator, directed)")
    t = subprocess.run([str(PY), "-m", "pytest", "-q"], cwd=wt, env=_env(), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    bad = [x for x in changed if x.startswith(FORBIDDEN) or not x.startswith(ALLOWED)]
    guard = {"codex_returncode_0": True, "protected_refs_in_codex_log": [], "files_changed": changed,
             "forbidden_files": bad, "non_empty_change": bool(changed), "tests_pass": t.returncode == 0,
             "tests_tail": t.stdout.strip().splitlines()[-1:] if t.stdout else [],
             "tests_run_by": "orchestrator", "one_change_declared": True,
             "one_change_reviewed_by_orchestrator": "PENDING", "note": "directed iteration: no Codex call"}
    guard["auto_pass"] = not bad and guard["non_empty_change"] and guard["tests_pass"]
    write_json(exp / "guard.json", guard)
    commit(f"{ref} [guard] automatic checks {'PASS' if guard['auto_pass'] else 'FAIL'} (directed iteration)")
    return {"ref": ref, "guard": guard}
