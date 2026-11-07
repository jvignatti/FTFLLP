"""SHA256 helpers and the hash registry (data/raw/file_hashes.json).

The registry stores names and hashes only. For ground truth, hashing a file
reads its bytes but never parses or prints them.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from src.utils.io import DATA_RAW, read_json, write_json

REGISTRY = DATA_RAW / "file_hashes.json"
CATEGORIES = ("corridors", "ground_truth", "manifests", "priors", "holdout")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_obj(obj) -> str:
    """Stable hash of a JSON-serialisable object (used for stage cache keys)."""
    return sha256_bytes(json.dumps(obj, sort_keys=True, default=str).encode())[:16]


def load_registry() -> dict:
    return read_json(REGISTRY)


def register(category: str, name: str, digest: str) -> None:
    if category not in CATEGORIES:
        raise ValueError(category)
    reg = load_registry()
    prev = reg[category].get(name)
    if prev and prev != digest:
        raise RuntimeError(
            f"{category}/{name} already registered with a different hash; "
            "re-registering is a protocol event — log it and remove the entry by hand."
        )
    reg[category][name] = digest
    write_json(REGISTRY, reg)


def registered(category: str, name: str) -> str | None:
    return load_registry()[category].get(name)


def verify(category: str, name: str, path: Path | str) -> str:
    want = registered(category, name)
    if want is None:
        raise RuntimeError(f"{category}/{name} has no registered hash")
    got = sha256_file(path)
    if got != want:
        raise RuntimeError(f"{category}/{name} hash mismatch (file changed since registration)")
    return got
