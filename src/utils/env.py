"""Load a local, gitignored .env into os.environ (no dependency).

- Real process/user env vars win; .env only fills what is unset.
- Values are never printed or logged.
- Only .env.example (placeholders) is committed.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from src.utils.io import REPO_ROOT

_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")

# Patterns that must never reach git (checked before every auto-commit and by tests/test_secrets.py)
SECRET_PATTERNS = {
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "postgres_dsn_with_password": re.compile(r"postgres(?:ql)?://[^:\s/]+:[^@\s<>]+@"),
}


def _parse(path: Path) -> dict[str, str]:
    out = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = _LINE.match(raw)
        if not m:
            continue
        k, v = m.group(1), m.group(2)
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        out[k] = v
    return out


def load_dotenv(path: Path = REPO_ROOT / ".env") -> list[str]:
    """Return the names (not values) of variables filled from .env.

    Values still identical to .env.example (unfilled placeholders) are skipped.
    """
    placeholders = _parse(path.parent / ".env.example")
    filled = []
    for k, v in _parse(path).items():
        if v == placeholders.get(k):
            continue
        if v and not os.environ.get(k):
            os.environ[k] = v
            filled.append(k)
    return filled


def find_secrets(text: str) -> list[str]:
    return [name for name, rx in SECRET_PATTERNS.items() if rx.search(text)]
