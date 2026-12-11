"""Google Street View access. The ONLY module in the repo that talks to GSV (OD-003).

- Metadata endpoint first (free); Static images only for deduplicated panos.
- Every image is cached by (pano_id, heading, pitch, fov, w, h). A cached key is
  never requested again, even across processes (the on-disk file is the cache).
- Every billable request is appended to a ledger (data/raw/api_ledger.jsonl) and
  checked against sampling.budget.max_image_requests before it is sent.
- The API key comes from GOOGLE_MAPS_API_KEY only and is never logged.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import requests

from src.utils.hashing import sha256_bytes
from src.utils.io import DATA_RAW

META_URL = "https://maps.googleapis.com/maps/api/streetview/metadata"
IMG_URL = "https://maps.googleapis.com/maps/api/streetview"

IMAGE_DIR = DATA_RAW / "images"
LEDGER = DATA_RAW / "api_ledger.jsonl"
META_CACHE = DATA_RAW / "metadata_cache.jsonl"


class BudgetExceeded(RuntimeError):
    pass


@dataclass(frozen=True)
class ImageKey:
    pano_id: str
    heading: float
    pitch: float
    fov: float
    width: int
    height: int

    def filename(self) -> str:
        return (f"{self.pano_id}_h{self.heading:07.3f}_p{self.pitch:+06.2f}"
                f"_f{self.fov:05.1f}_{self.width}x{self.height}.jpg")


def _api_key() -> str:
    key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not key:
        raise RuntimeError("GOOGLE_MAPS_API_KEY is not set")
    return key


def billable_requests_this_month(ledger: Path = LEDGER) -> int:
    if not ledger.exists():
        return 0
    month = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
    n = 0
    with open(ledger, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("billable") and r["ts"].startswith(month):
                n += 1
    return n


def billable_requests_total(ledger: Path = LEDGER) -> int:
    if not ledger.exists():
        return 0
    with open(ledger, encoding="utf-8") as f:
        return sum(1 for line in f if json.loads(line).get("billable"))


class GSVClient:
    def __init__(self, sampling_cfg: dict, image_dir: Path = IMAGE_DIR,
                 ledger: Path = LEDGER, session: requests.Session | None = None):
        self.cfg = sampling_cfg
        self.image_dir = Path(image_dir)
        self.ledger = Path(ledger)
        self.session = session or requests.Session()
        self.max_requests = sampling_cfg["budget"]["max_image_requests"]
        http = sampling_cfg["http"]
        self.retries, self.backoff = http["max_retries"], http["backoff_s"]
        self.min_interval = 1.0 / http["requests_per_second"]
        self._last = 0.0
        self._lock = threading.Lock()
        self.calls = {"metadata": 0, "image": 0, "image_cache_hit": 0}

    # ---------- low level ----------
    def _throttle(self):
        with self._lock:
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def _get(self, url: str, params: dict) -> requests.Response:
        params = {**params, "key": _api_key()}
        err = None
        for attempt in range(self.retries + 1):
            self._throttle()
            try:
                r = self.session.get(url, params=params, timeout=30, allow_redirects=False)
                if r.status_code in (429, 500, 502, 503, 504):
                    err = f"HTTP {r.status_code}"
                else:
                    return r
            except requests.RequestException as e:  # never echo the URL (contains key)
                err = type(e).__name__
            time.sleep(self.backoff * (2 ** attempt))
        raise RuntimeError(f"GSV request failed after retries: {err}")

    def _log(self, rec: dict):
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        rec["ts"] = dt.datetime.now(dt.timezone.utc).isoformat()
        with open(self.ledger, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    # ---------- metadata (free) ----------
    def metadata(self, lat: float, lon: float, radius_m: int, source: str) -> dict:
        ck = f"{lat:.7f},{lon:.7f},{radius_m},{source}"
        cache = _load_meta_cache()
        if ck in cache:
            return cache[ck]
        r = self._get(META_URL, {"location": f"{lat},{lon}", "radius": radius_m, "source": source})
        self.calls["metadata"] += 1
        out = r.json()
        out.pop("copyright", None)
        self._log({"kind": "metadata", "billable": False, "status": out.get("status")})
        _append_meta_cache(ck, out)
        return out

    # ---------- static images (billable) ----------
    def image_path(self, key: ImageKey) -> Path:
        return self.image_dir / key.filename()

    def fetch_image(self, key: ImageKey) -> tuple[Path, str, str | None]:
        """Return (path, sha256, request_timestamp or None if cache hit)."""
        path = self.image_path(key)
        if path.exists():
            self.calls["image_cache_hit"] += 1
            return path, sha256_bytes(path.read_bytes()), None
        if billable_requests_total(self.ledger) >= self.max_requests:
            raise BudgetExceeded(f"max_image_requests={self.max_requests} reached; ask JC")
        params = {
            "pano": key.pano_id, "heading": f"{key.heading:.3f}", "pitch": f"{key.pitch:.2f}",
            "fov": f"{key.fov:.1f}", "size": f"{key.width}x{key.height}",
            "return_error_code": "true", "source": self.cfg["sampling"]["source"],
        }
        ts = dt.datetime.now(dt.timezone.utc).isoformat()
        r = self._get(IMG_URL, params)
        self.calls["image"] += 1
        self._log({"kind": "image", "billable": True, "status": r.status_code, "file": key.filename()})
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image"):
            raise RuntimeError(f"image request failed: HTTP {r.status_code} for {key.filename()}")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(r.content)
        tmp.replace(path)
        return path, sha256_bytes(r.content), ts


_meta_cache: dict | None = None


def _load_meta_cache() -> dict:
    global _meta_cache
    if _meta_cache is None:
        _meta_cache = {}
        if META_CACHE.exists():
            with open(META_CACHE, encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    _meta_cache[r["k"]] = r["v"]
    return _meta_cache


def _append_meta_cache(k: str, v: dict):
    _load_meta_cache()[k] = v
    META_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(META_CACHE, "a", encoding="utf-8") as f:
        f.write(json.dumps({"k": k, "v": v}) + "\n")
