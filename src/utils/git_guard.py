"""Fail-closed checks for agent-generated commits. Never log credential values."""
from __future__ import annotations

import subprocess
from pathlib import Path, PurePosixPath

from src.utils.env import find_secrets

_TEXT = {".py", ".md", ".json", ".jsonl", ".yaml", ".yml", ".csv", ".txt", ".patch", ".ini", ".sql"}
_PRIVATE = {"codex_events.jsonl", "codex_stderr.txt", "last_message.txt", "credentials.json",
            "secrets.json", ".mcp.json", ".claude.json", "decisions.jsonl", "labels_snapshot.json"}


def _git(cwd: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=cwd, stderr=subprocess.DEVNULL)


def _names(raw: bytes) -> list[str]:
    return [p.decode("utf-8") for p in raw.split(b"\0") if p]


def _allowed(name: str, prefixes: tuple[str, ...], forbidden: tuple[str, ...]) -> bool:
    p = PurePosixPath(name)
    return (
        any(name.startswith(x) for x in prefixes)
        and not any(name.startswith(x) for x in forbidden)
        and p.suffix.lower() in _TEXT
        and not any(part.startswith(".") or part.lower() in ("codex", "private", "secrets") for part in p.parts)
        and p.name.lower() not in _PRIVATE
    )


def validate_staged(cwd: Path, msg: str, prefixes: tuple[str, ...],
                    forbidden: tuple[str, ...] = ()) -> None:
    if find_secrets(msg):
        raise RuntimeError("Commit blocked: potential credential in commit message.")
    for path in _names(_git(cwd, "diff", "--cached", "--name-only", "--no-renames", "-z")):
        if not _allowed(path, prefixes, forbidden):
            raise RuntimeError("Commit blocked: staged path outside the approved scope.")
    for path in _names(_git(cwd, "diff", "--cached", "--name-only", "--no-renames",
                            "--diff-filter=ACMRT", "-z")):
        entry = _git(cwd, "ls-files", "--stage", "-z", "--", path)
        if not entry.startswith(b"100644 ") and not entry.startswith(b"100755 "):
            raise RuntimeError("Commit blocked: non-regular staged file.")
        try:
            content = _git(cwd, "show", ":" + path).decode("utf-8")
        except UnicodeError:
            raise RuntimeError("Commit blocked: non-UTF-8 staged file.") from None
        if "\0" in content or find_secrets(content):
            raise RuntimeError("Commit blocked: possible secret or binary content in staged file.")


def stage_approved(cwd: Path, msg: str, prefixes: tuple[str, ...],
                   forbidden: tuple[str, ...] = (), *, reject_other: bool = False) -> None:
    """Stage only allowed text files; preserve existing unrelated staged changes by refusing."""
    validate_staged(cwd, msg, prefixes, forbidden)
    candidates = set(_names(_git(cwd, "ls-files", "-m", "-d", "-o", "--exclude-standard", "-z")))
    approved = sorted(p for p in candidates if _allowed(p, prefixes, forbidden))
    if reject_other and candidates.difference(approved):
        raise RuntimeError("Commit blocked: worktree contains changes outside the approved scope.")
    if approved:
        _git(cwd, "--literal-pathspecs", "add", "-A", "--", *approved)
    try:
        validate_staged(cwd, msg, prefixes, forbidden)
    except RuntimeError:
        if approved:   # do not leave a blocked file staged for the next manual commit
            _git(cwd, "--literal-pathspecs", "reset", "-q", "--", *approved)
        raise
