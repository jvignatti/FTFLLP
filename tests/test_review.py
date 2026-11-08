"""Review server: decisions validated, stored with role not email, and never read by evaluation."""
import json
from pathlib import Path

import pandas as pd
import pytest

import src.review.server as srv

ROOT = Path(__file__).resolve().parents[1]


class FakeStore:
    blind = {}

    def representative(self, name, key):
        return {"image_id": 1, "pole_box": [0, 0, 1, 1], "method": "representative"}

    def run(self, name):
        return pd.DataFrame({"asset_key": [7], "has_luminaire": [True]}), None


def test_record_validates_and_stores(tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "AUDIT", tmp_path / "d.jsonl")
    r = srv.record({"run": "x/y", "asset_key": 7, "decision": "no_light", "sightings": {"7_0": "no_light", "7_1": "bogus"}}, FakeStore())
    assert r["reviewed_has_luminaire"] is False and r["predicted_has_luminaire"] is True
    assert r["sightings"] == {"7_0": "no_light"} and r["reviewer"] == "JC"
    with pytest.raises(ValueError):
        srv.record({"run": "x/y", "asset_key": 7, "decision": "maybe"}, FakeStore())
    with pytest.raises(KeyError):
        srv.record({"run": "x/y", "asset_key": 99, "decision": "accept"}, FakeStore())
    srv.record({"run": "x/y", "asset_key": 7, "decision": "accept"}, FakeStore())
    assert srv.latest_decisions("x/y")[("x/y", 7)]["decision"] == "accept"   # latest wins
    assert "@" not in (tmp_path / "d.jsonl").read_text()


def test_server_binds_localhost_only():
    assert '("127.0.0.1", port)' in (ROOT / "src/review/server.py").read_text(encoding="utf-8")


def test_evaluation_never_reads_audit_labels():
    for p in (ROOT / "src/evaluation").rglob("*.py"):
        t = p.read_text(encoding="utf-8")
        assert "decisions.jsonl" not in t and "src.review" not in t, p


def test_blind_record_hides_prediction(tmp_path, monkeypatch):
    """Prediction-blind labelling (OD-020): the stored record must not carry the pipeline's call."""
    monkeypatch.setattr(srv, "AUDIT", tmp_path / "d.jsonl")
    monkeypatch.setattr(srv, "_audit_file", lambda run: tmp_path / "intake.jsonl")
    st = FakeStore()
    st.blind = {"benchmark/B1": True}
    r = srv.record({"run": "benchmark/B1", "asset_key": 7, "decision": "has_light"}, st)
    assert r["blind"] is True and r["predicted_has_luminaire"] is None and r["reviewed_has_luminaire"] is True
    assert r["label_target"]["image_id"] == 1
    assert (tmp_path / "intake.jsonl").exists() and not (tmp_path / "d.jsonl").exists()
