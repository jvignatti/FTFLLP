"""Repo paths, config loading, JSON/YAML IO."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"
# Refinement worktrees (code on a branch) point at the main checkout's data with FTFLLP_DATA_ROOT,
# so images and caches are shared without links. Default: this checkout's data/.
DATA_ROOT = Path(os.environ.get("FTFLLP_DATA_ROOT") or REPO_ROOT / "data")
DATA_RAW = DATA_ROOT / "raw"
SHARED_PROCESSED = DATA_ROOT / "processed"
# A sandboxed worktree may not be allowed to write to the shared data root: it then writes to a local
# processed dir (FTFLLP_PROCESSED_ROOT) and still READS shared caches (see cache_lookup).
DATA_PROCESSED = Path(os.environ.get("FTFLLP_PROCESSED_ROOT") or SHARED_PROCESSED)


def cache_lookup(name: str) -> Path:
    """Path of a cache file: the local copy if present, else the shared one if present, else the local path."""
    local, shared = DATA_PROCESSED / "cache" / name, SHARED_PROCESSED / "cache" / name
    return local if local.exists() or not shared.exists() else shared
EXPERIMENTS = REPO_ROOT / "experiments"


def data_path(rel: str) -> Path:
    """Resolve a config path like 'data/raw/corridors/x.geojson' against DATA_ROOT (shared across worktrees)."""
    rel = rel.replace("\\", "/")
    return DATA_ROOT / rel[len("data/"):] if rel.startswith("data/") else REPO_ROOT / rel

CONFIG_NAMES = ("sampling", "detection", "geolocation", "evaluation")


def load_config(name: str) -> dict:
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_all_configs() -> dict[str, dict]:
    return {n: load_config(n) for n in CONFIG_NAMES}


def set_dotted(cfgs: dict, dotted: str, value: Any) -> dict:
    """Return a deep copy of cfgs with `config.path.to.key = value` applied.

    Used only by sweeps: one parameter, many values, one iteration.
    """
    out = copy.deepcopy(cfgs)
    parts = dotted.split(".")
    node = out
    for p in parts[:-1]:
        node = node[p]
    if parts[-1] not in node:
        raise KeyError(f"unknown config key {dotted}")
    node[parts[-1]] = value
    return out


def get_dotted(cfgs: dict, dotted: str) -> Any:
    node = cfgs
    for p in dotted.split("."):
        node = node[p]
    return node


def read_json(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=str)
        f.write("\n")


def write_yaml(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(obj, f, sort_keys=False, allow_unicode=True)
