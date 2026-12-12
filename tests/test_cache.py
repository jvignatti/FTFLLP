"""The same image key is never requested twice; budget hard stop is enforced before any request."""
from __future__ import annotations

import pytest

from src.imagery.gsv import BudgetExceeded, GSVClient, ImageKey


class FakeResp:
    def __init__(self):
        self.status_code = 200
        self.headers = {"content-type": "image/jpeg"}
        self.content = b"\xff\xd8fakejpeg"

    def json(self):
        return {"status": "OK", "pano_id": "P1", "location": {"lat": 0.0, "lng": 0.0}, "date": "2023-07"}


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, params=None, timeout=None, allow_redirects=True):
        assert allow_redirects is False   # a redirect could forward the API key to another host
        self.calls.append((url, dict(params)))
        return FakeResp()


CFG = {"sampling": {"source": "outdoor"}, "budget": {"max_image_requests": 3},
       "http": {"max_retries": 0, "backoff_s": 0, "requests_per_second": 1000}}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test-key")
    s = FakeSession()
    return GSVClient(CFG, image_dir=tmp_path / "img", ledger=tmp_path / "ledger.jsonl", session=s), s, tmp_path


def test_same_key_never_requested_twice(client):
    c, s, _ = client
    k = ImageKey("P1", 45.0, 10.0, 90.0, 640, 640)
    p1, h1, ts1 = c.fetch_image(k)
    p2, h2, ts2 = c.fetch_image(k)
    assert len(s.calls) == 1 and p1 == p2 and h1 == h2 and ts1 and ts2 is None
    assert c.calls["image"] == 1 and c.calls["image_cache_hit"] == 1


def test_cache_survives_new_client(client, tmp_path):
    c, s, tp = client
    k = ImageKey("P1", 45.0, 10.0, 90.0, 640, 640)
    c.fetch_image(k)
    s2 = FakeSession()
    c2 = GSVClient(CFG, image_dir=tp / "img", ledger=tp / "ledger.jsonl", session=s2)
    c2.fetch_image(k)
    assert s2.calls == []


def test_distinct_keys_distinct_requests(client):
    c, s, _ = client
    c.fetch_image(ImageKey("P1", 45.0, 10.0, 90.0, 640, 640))
    c.fetch_image(ImageKey("P1", 135.0, 10.0, 90.0, 640, 640))
    assert len(s.calls) == 2


def test_budget_hard_stop(client):
    c, s, _ = client
    for h in (0.0, 90.0, 180.0):
        c.fetch_image(ImageKey("P1", h, 10.0, 90.0, 640, 640))
    with pytest.raises(BudgetExceeded):
        c.fetch_image(ImageKey("P1", 270.0, 10.0, 90.0, 640, 640))
    assert len(s.calls) == 3


def test_key_never_written_to_ledger(client):
    c, s, tp = client
    c.fetch_image(ImageKey("P1", 45.0, 10.0, 90.0, 640, 640))
    assert "test-key" not in (tp / "ledger.jsonl").read_text()
