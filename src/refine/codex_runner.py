"""Run Codex (`codex exec`) as labeler / tuner, with a full audit trail.

Every call records: the exact prompt (and its SHA256), attached image hashes, the output schema, the
Codex session/thread id, the full JSONL event log (local), the final message, and a guard scan of
the event log for any reference to protected locations (holdout, GT, review decisions).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from src.utils.hashing import sha256_bytes, sha256_file



def _protected() -> re.Pattern:
    from src.evaluation.run import protected_pattern   # evaluation owns the protected locations
    return re.compile(protected_pattern(), re.I)


def run_codex(prompt: str, workdir: Path, record_dir: Path, images: list[Path] | None = None,
              schema: dict | None = None, sandbox: str = "read-only", extra: list[str] | None = None,
              timeout_s: int = 1800) -> dict:
    record_dir.mkdir(parents=True, exist_ok=True)
    (record_dir / "prompt.md").write_text(prompt, encoding="utf-8")
    exe = shutil.which("codex")                      # npm installs a .cmd shim on Windows
    if not exe:
        raise RuntimeError("codex CLI not found on PATH")
    cmd = [exe, "exec", "--json", "-s", sandbox, "-C", str(workdir), "--skip-git-repo-check",
           "-o", str(record_dir / "last_message.txt")]
    if schema is not None:
        (record_dir / "schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
        cmd += ["--output-schema", str(record_dir / "schema.json")]
    for im in images or []:
        cmd += ["-i", str(im)]
    cmd += extra or []
    cmd += ["-"]                                   # prompt via stdin
    p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout_s)
    ev = record_dir / "codex_events.jsonl"
    ev.write_text(p.stdout, encoding="utf-8")
    (record_dir / "codex_stderr.txt").write_text(p.stderr[-20000:], encoding="utf-8")
    thread = None
    for line in p.stdout.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        thread = thread or e.get("thread_id") or (e.get("msg") or {}).get("thread_id") or e.get("session_id")
    hits = sorted(set(m.group(0) for m in _protected().finditer(p.stdout)))
    last = (record_dir / "last_message.txt")
    rec = {
        "returncode": p.returncode, "thread_id": thread,
        "prompt_sha256": sha256_bytes(prompt.encode("utf-8")),
        "images": [{"file": Path(i).name, "sha256": sha256_file(i)} for i in images or []],
        "schema_sha256": sha256_bytes(json.dumps(schema).encode()) if schema else None,
        "events_sha256": sha256_file(ev), "events_lines": len(p.stdout.splitlines()),
        "last_message_sha256": sha256_file(last) if last.exists() else None,
        "guard_protected_refs": hits, "guard_pass": p.returncode == 0 and not hits,
    }
    (record_dir / "call.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    rec["last_message"] = last.read_text(encoding="utf-8") if last.exists() else ""
    return rec
