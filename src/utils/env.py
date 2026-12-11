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
    "postgres_dsn_with_password": re.compile(r"postgres(?:ql)?(?:\+[a-zA-Z0-9_]+)?://[^:\s/]+:[^@\s<>]+@"),
    "github_token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    "ai_api_key": re.compile(r"\bsk-(?:proj-|ant-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}"),
    "huggingface_token": re.compile(r"\bhf_[A-Za-z0-9]{25,}"),
    "aws_access_key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "slack_token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    "private_key": re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    "jwt": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),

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
    hits = [name for name, rx in SECRET_PATTERNS.items() if rx.search(text)]
    # Generic provider keys (e.g. TomTom) do not have reliable public prefixes.
    # Match literal assignments, not variable references or example placeholders.
    assignment = re.compile(
        r"(?m)^\s*(?:export\s+)?([A-Z0-9_]*(?:API_KEY|ACCESS_TOKEN|CLIENT_SECRET|SECRET_KEY|PASSWORD))\s*=\s*([A-Za-z0-9_./+=-]{12,})"
    )
    quoted = re.compile(
        r"(?im)^\s*[\"']?([A-Z0-9_]*(?:API_KEY|ACCESS_TOKEN|CLIENT_SECRET|SECRET_KEY|PASSWORD))[\"']?\s*[:=]\s*[\"']([A-Za-z0-9_./+=-]{12,})[\"']"
    )
    for m in list(assignment.finditer(text)) + list(quoted.finditer(text)):
        value = m.group(2)
        if not re.match(r"(?:your[-_]|example|placeholder|dummy|replace[-_]|test[-_]|changeme)", value, re.I):
            hits.append("literal_secret_assignment")
            break
    # Detect actual loaded credentials without exposing their values or names.
    for name, value in os.environ.items():
        if len(value) >= 12 and re.search(r"(?:API_KEY|ACCESS_TOKEN|CLIENT_SECRET|SECRET_KEY|PASSWORD)$", name, re.I):
            if value in text:
                hits.append("configured_secret")
                break
    return list(dict.fromkeys(hits))
