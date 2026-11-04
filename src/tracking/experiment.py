"""Iteration records: experiments/iter_NNN/, registry.csv, iteration_log.md."""
from __future__ import annotations

import csv
import datetime as dt
import subprocess
import sys

from src.utils.io import EXPERIMENTS, REPO_ROOT, write_json, write_yaml

REGISTRY = EXPERIMENTS / "registry.csv"
LOG = EXPERIMENTS / "iteration_log.md"


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "no-commit-yet"


def git_dirty() -> bool:
    try:
        out = subprocess.check_output(["git", "status", "--porcelain", "--", "src", "config"], cwd=REPO_ROOT, text=True)
        return bool(out.strip())
    except Exception:
        return True


def iter_dir(iter_id: str):
    d = EXPERIMENTS / iter_id
    (d / "figures").mkdir(parents=True, exist_ok=True)
    return d


def freeze_requirements(d):
    out = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True) if _has_pip() else \
        subprocess.check_output(["uv", "pip", "freeze", "--python", sys.executable], text=True)
    (d / "requirements_frozen.txt").write_text(out, encoding="utf-8")


def _has_pip() -> bool:
    try:
        import pip  # noqa: F401
        return True
    except ImportError:
        return False


def read_registry() -> list[dict]:
    if not REGISTRY.exists():
        return []
    with open(REGISTRY, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def append_registry(row: dict):
    with open(REGISTRY, encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    rows = [r for r in read_registry() if r["iter_id"] != row["iter_id"]]  # re-run replaces (logged in notes)
    rows.append({k: row.get(k, "") for k in header})
    with open(REGISTRY, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)


def append_log(text: str):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("\n" + text.rstrip() + "\n")


def snapshot(d, snap: dict):
    write_yaml(d / "config_snapshot.yaml", snap)


def write_metrics(d, metrics: dict):
    write_json(d / "metrics.json", metrics)


def today() -> str:
    return dt.date.today().isoformat()
