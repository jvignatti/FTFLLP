"""No keys or passwords in anything git tracks; .env stays ignored; .env.example has placeholders only."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from src.utils.env import find_secrets, load_dotenv
from src.utils.git_guard import stage_approved

ROOT = Path(__file__).resolve().parents[1]


def _tracked() -> list[Path]:
    out = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, text=True)
    return [ROOT / p for p in out.splitlines() if p]


def test_no_secrets_in_tracked_or_trackable_files():
    bad = []
    for p in _tracked():
        if p.suffix in (".png", ".jpg", ".jpeg", ".parquet", ".pyc") or not p.is_file():
            continue
        hits = find_secrets(p.read_text(encoding="utf-8", errors="ignore"))
        if hits:
            bad.append(f"{p.relative_to(ROOT)}: {hits}")
    assert not bad, bad


def test_env_is_ignored_and_example_is_not():
    def ignored(name):
        return subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT).returncode == 0
    assert ignored(".env") and ignored(".env.local")
    assert not ignored(".env.example")


def test_detector_catches_real_shapes():
    assert find_secrets("GOOGLE_MAPS_API_KEY=AIza" + "A" * 35)
    assert find_secrets("postgresql://postgres:" + "s3cret" + "@localhost:5432/x")
    assert not find_secrets("postgresql://postgres:<password>@localhost:5432/ftfllp")
    assert not find_secrets("GOOGLE_MAPS_API_KEY=your-google-maps-api-key")


def test_load_dotenv_fills_only_unset(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('# c\nFOO_A="from_file"\nFOO_B=from_file\n', encoding="utf-8")
    monkeypatch.delenv("FOO_A", raising=False)
    monkeypatch.setenv("FOO_B", "from_env")
    assert load_dotenv(f) == ["FOO_A"]
    import os
    assert os.environ["FOO_A"] == "from_file" and os.environ["FOO_B"] == "from_env"


def test_unfilled_placeholders_are_skipped(tmp_path, monkeypatch):
    (tmp_path / ".env.example").write_text("FOO_KEY=your-key\nFOO_X=\n", encoding="utf-8")
    (tmp_path / ".env").write_text("FOO_KEY=your-key\nFOO_X=real\n", encoding="utf-8")
    monkeypatch.delenv("FOO_KEY", raising=False)
    monkeypatch.delenv("FOO_X", raising=False)
    assert load_dotenv(tmp_path / ".env") == ["FOO_X"]


def test_additional_provider_shapes():
    assert "github_token" in find_secrets("ghp_" + "A" * 36)
    assert "ai_api_key" in find_secrets("sk-" + "B" * 32)
    assert "huggingface_token" in find_secrets("hf_" + "C" * 34)
    assert "aws_access_key" in find_secrets("AKIA" + "D" * 16)
    assert "private_key" in find_secrets("-----BEGIN " + "PRIVATE KEY-----")
    assert "literal_secret_assignment" in find_secrets("TOMTOM_API_KEY=" + "E" * 32)
    assert "postgres_dsn_with_password" in find_secrets("postgresql+psycopg://user:" + "secret" + "@localhost/db")


def test_configured_secret_is_detected(monkeypatch):
    value = "random" + "credential" + "value"
    monkeypatch.setenv("TOMTOM_API_KEY", value)
    assert "configured_secret" in find_secrets("output: " + value)


def test_local_artifacts_are_ignored():
    for name in ("credentials.json", "file.pem", "test.db", "codex_events.jsonl",
                 "experiments/ref_999/codex/last_message.txt", ".mcp.json"):
        assert subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT).returncode == 0


def test_blocked_secret_is_not_left_staged(tmp_path):
    def git(*a):
        return subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout
    git("init", "-q")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "base")
    (tmp_path / "experiments").mkdir()
    (tmp_path / "experiments" / "x.json").write_text("ghp_" + "A" * 36, encoding="utf-8")
    with pytest.raises(RuntimeError, match="possible secret"):
        stage_approved(tmp_path, "msg", ("experiments/",))
    assert git("diff", "--cached", "--name-only") == ""


def test_auto_commits_go_through_the_guard():
    """Only git_guard may stage files; only the explicit --push option in cli.py may publish."""
    for p in (ROOT / "src").rglob("*.py"):
        t = p.read_text(encoding="utf-8")
        assert p.name == "git_guard.py" or '"add", "-A"' not in t, p
        assert p == ROOT / "src" / "cli.py" or '"push"' not in t, p
