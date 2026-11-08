"""FTFLLP command line. Run as: python -m src.cli <command>

  env-check            Step 0: log GPU/torch/env vars (set/unset only) to experiments/iter_000/env.txt
  db-init              Step 0.4: apply db/schema.sql to FTFLLP_PG_DSN, print postgis_full_version()
  register-corridor    Hash + register data/raw/corridors/montpelier_main.geojson
  register-gt          Hash + register GT files in the GT dir (sha256 only; never parsed)
  plan-manifest        Step 2.1-2.4: metadata, pano dedup, planned requests + cost (no billable calls)
  download             Step 2.5-2.6: download images, write + register manifest (<=2,500 pre-approved)
  review               Local accept/deny review of predicted poles (http://127.0.0.1:8765)
  review-stats         Summarise review decisions (audit labels; not ground truth)
  qa-map ITER          Re-render an iteration's QA map from its saved outputs (no API calls)
  run-iter ITER        Run one planned iteration (iter_001..iter_005)
  run-session          Run iter_001..iter_005 in order, commit (+push) after each; stops on hard stops
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys

from src.utils.io import EXPERIMENTS, REPO_ROOT, write_json

PRE_APPROVED_REQUESTS = 2500
ENV_VARS = ("GOOGLE_MAPS_API_KEY", "FTFLLP_PG_DSN", "TOMTOM_API_KEY")


def env_status() -> dict[str, str]:
    from src.evaluation.run import gt_env_status  # the GT env var name lives only in src/evaluation
    out = {v: ("set" if os.environ.get(v) else "unset") for v in ENV_VARS}
    out.update(gt_env_status())
    return out


def cmd_env_check(_):
    import torch
    lines = [f"python: {sys.version.split()[0]} ({platform.platform()})",
             f"torch: {torch.__version__}  cuda build: {torch.version.cuda}",
             f"torch.cuda.is_available(): {torch.cuda.is_available()}"]
    if torch.cuda.is_available():
        lines.append(f"device: {torch.cuda.get_device_name(0)}")
    import transformers
    lines.append(f"transformers: {transformers.__version__}")
    try:
        smi = subprocess.check_output(["nvidia-smi"], text=True)
    except Exception as e:
        smi = f"nvidia-smi failed: {e}"
    lines += ["", "env vars (set/unset only):"] + [f"  {k}: {v}" for k, v in env_status().items()]
    try:
        from src.storage.postgis import connect
        with connect() as c:
            lines.append("postgis: " + c.execute("SELECT postgis_full_version()").fetchone()[0])
    except Exception as e:
        lines.append(f"postgis: unreachable ({type(e).__name__})")
    lines += ["", "nvidia-smi:", smi]
    out = EXPERIMENTS / "iter_000" / "env.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:12]))
    print(f"-> {out.relative_to(REPO_ROOT)}")


def cmd_db_init(_):
    from src.storage.postgis import apply_schema
    print(apply_schema())


def cmd_register_corridor(a):
    from src.utils.hashing import register, sha256_file
    from src.utils.io import load_config
    s = load_config("sampling")
    from src.utils.io import data_path
    p = data_path(s["corridors"][a.corridor]["file"])
    h = sha256_file(p)
    register("corridors", a.corridor, h)
    print(f"corridors/{a.corridor} registered: {h}")


def cmd_register_gt(_):
    from src.evaluation.run import register_gt
    from src.utils.io import load_config
    print(json.dumps(register_gt(load_config("evaluation"))))


def _client():
    from src.imagery.gsv import GSVClient
    from src.utils.io import load_config
    return GSVClient(load_config("sampling"))


def cmd_plan_manifest(a):
    from src.sampling.manifest import discover_panos
    from src.utils.io import load_config
    s = load_config("sampling")
    _, summary = discover_panos(a.corridor, s, _client())
    summary["pre_approved_limit"] = PRE_APPROVED_REQUESTS
    summary["needs_jc_approval"] = summary["planned_image_requests"] > PRE_APPROVED_REQUESTS
    out = EXPERIMENTS / "iter_000" / "plan.json" if a.corridor == "montpelier_main" else EXPERIMENTS / f"plan_{a.corridor}.json"
    write_json(out, summary)
    print(json.dumps(summary, indent=2))


def cmd_download(a):
    import pandas as pd
    from src.imagery.gsv import billable_requests_total
    from src.sampling.manifest import download_and_write_manifest, image_keys, panos_path
    from src.utils.io import load_config
    s = load_config("sampling")
    panos = pd.read_parquet(panos_path(a.corridor))
    keys = image_keys(panos, s)
    planned = len(keys)
    if planned > PRE_APPROVED_REQUESTS and not a.approved_by_jc:
        sys.exit(f"STOP: {planned} planned requests > {PRE_APPROVED_REQUESTS} pre-approved. Ask JC, then rerun with --approved-by-jc.")
    if billable_requests_total() + planned > s["budget"]["max_image_requests"]:
        sys.exit("STOP: would exceed sampling.budget.max_image_requests — ask JC.")
    man, h = download_and_write_manifest(panos, s, _client(), a.corridor)
    print(f"manifest: {len(man)} images, sha256 {h} (registered)")


def _git(*args, check=True):
    return subprocess.run(["git", *args], cwd=REPO_ROOT, check=check, capture_output=True, text=True)


def _commit(msg: str, push: bool):
    from src.utils.env import find_secrets
    _git("add", "-A")
    staged = _git("diff", "--cached", "--name-only").stdout.split()
    leaks = [f for f in staged if f == ".env" or (f.startswith(".env.") and f != ".env.example")]
    leaks += [f"secret pattern ({', '.join(h)})" for h in [find_secrets(_git("diff", "--cached").stdout)] if h]
    if leaks:
        _git("reset", "-q")
        sys.exit(f"REFUSING TO COMMIT: possible secret staged: {leaks}. Nothing committed; ask JC.")
    if _git("diff", "--cached", "--quiet", check=False).returncode == 0:
        return
    _git("commit", "-m", msg + "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    if push and _git("remote", check=False).stdout.strip():
        r = _git("push", check=False)
        print("push:", "ok" if r.returncode == 0 else r.stderr.strip()[:300])


def cmd_run_iter(a, iters=None):
    from src.pipeline.iterate import HardStop, run_iteration
    for it in iters or [a.iter]:
        if not a.allow_dirty:
            from src.tracking.experiment import git_dirty
            if git_dirty():
                sys.exit("src/ or config/ has uncommitted changes; commit first (reproducibility) or pass --allow-dirty")
        try:
            r = run_iteration(it, use_db=not a.no_db)
        except HardStop as e:
            from src.pipeline.iterate import AwaitingJC
            if isinstance(e, AwaitingJC):
                print(f"PAUSED before {it} — waiting on JC: {e}")
                return
            print(f"HARD STOP before/at {it}: {e}")
            _commit(f"{it}: hard stop — {str(e).splitlines()[0][:120]}", a.push)
            return
        d = r["decision"]
        v = r["metrics"].get("val", {}).get("luminaire", {})
        print(f"{it}: {d['verdict']} recall={v.get('recall')} precision={v.get('precision')}")
        from src.pipeline.iterate import plan
        _commit(f"{it}: {plan()[it]['change']} — {d['verdict']} (AGENT-DECIDED, pending JC review)", a.push)
        if d.get("hard_stop") or not r["evaluated"]:
            print("stopping:", d.get("hard_stop") or "not evaluated (no GT)")
            return


def cmd_qa_map(a):
    from src.pipeline.iterate import rebuild_qa_map
    print(rebuild_qa_map(a.iter))


def cmd_explore(a):
    from src.pipeline.explore import run
    run(a.id)


def cmd_review(a):
    from src.review.server import serve
    serve(a.port, open_browser=not a.no_browser and not a.lan, lan=a.lan)


def cmd_review_stats(a):
    from src.review.stats import summary
    print(json.dumps(summary(a.run), indent=2))


def cmd_chain(a):
    from src.pipeline.chain import run
    run()


def cmd_run_session(a):
    cmd_run_iter(a, iters=[f"iter_{i:03d}" for i in range(1, 6)])


def main(argv=None):
    p = argparse.ArgumentParser(prog="ftfllp", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("env-check").set_defaults(f=cmd_env_check)
    sp.add_parser("db-init").set_defaults(f=cmd_db_init)
    rc = sp.add_parser("register-corridor")
    rc.add_argument("--corridor", default="montpelier_main")
    rc.set_defaults(f=cmd_register_corridor)
    sp.add_parser("register-gt").set_defaults(f=cmd_register_gt)
    pm = sp.add_parser("plan-manifest")
    pm.add_argument("--corridor", default="montpelier_main")
    pm.set_defaults(f=cmd_plan_manifest)
    e = sp.add_parser("explore", help="pre-GT candidates from config/candidates.yaml (no API calls)")
    e.add_argument("--id", default="explore_001")
    e.set_defaults(f=cmd_explore)
    sp.add_parser("chain", help="provisional overnight chain (config/overnight_chain.yaml)").set_defaults(f=cmd_chain)
    rv = sp.add_parser("review", help="local accept/deny review server (127.0.0.1 only)")
    rv.add_argument("--port", type=int, default=8765)
    rv.add_argument("--no-browser", action="store_true")
    rv.add_argument("--lan", action="store_true",
                    help="listen on the local network (not the internet) with a per-start access key")
    rv.set_defaults(f=cmd_review)
    rs = sp.add_parser("review-stats", help="summarise review decisions")
    rs.add_argument("--run", default=None)
    rs.set_defaults(f=cmd_review_stats)
    q = sp.add_parser("qa-map", help="re-render an iteration's QA map (no API calls)")
    q.add_argument("iter")
    q.set_defaults(f=cmd_qa_map)
    d = sp.add_parser("download")
    d.add_argument("--approved-by-jc", action="store_true")
    d.add_argument("--corridor", default="montpelier_main")
    d.set_defaults(f=cmd_download)
    for name, fn in (("run-iter", cmd_run_iter), ("run-session", cmd_run_session)):
        r = sp.add_parser(name)
        if name == "run-iter":
            r.add_argument("iter")
        r.add_argument("--no-db", action="store_true", help="skip PostGIS (logged in run_info)")
        r.add_argument("--allow-dirty", action="store_true")
        r.add_argument("--push", action="store_true", help="git push after each commit if a remote exists")
        r.set_defaults(f=fn)
    a = p.parse_args(argv)
    from src.utils.env import load_dotenv
    filled = load_dotenv()
    if filled:
        print(f"loaded from .env (values hidden): {', '.join(sorted(filled))}")
    a.f(a)


if __name__ == "__main__":
    main()
