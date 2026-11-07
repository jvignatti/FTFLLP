"""Local review server: QA map + accept/deny panel for each predicted pole (GIS audit loop).

    python -m src.cli review                 # http://127.0.0.1:8765

- Binds to 127.0.0.1 only. Serves images by integer image_id only (no file paths from the client).
- Decisions are appended to data/processed/audit/decisions.jsonl (gitignored); the latest entry per
  (run, asset_key) wins. Reviewer is recorded as a role ("JC"), never an email.
- Audit labels are this project's own labels (CLAUDE.md, Level 3). They are NOT ground truth and are
  never read by src/evaluation. See OD-014 for how they may be used without leaking into VAL metrics.
"""
from __future__ import annotations

import datetime as dt
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd

from src.utils.geo import to_geo
from src.utils.io import DATA_PROCESSED, DATA_RAW, load_config

HERE = Path(__file__).resolve().parent
AUDIT = DATA_PROCESSED / "audit" / "decisions.jsonl"
DECISIONS = {"accept", "no_light", "has_light", "not_pole", "wrong_location", "unsure"}
SIGHTING_LABELS = {"light", "no_light", "unsure", ""}
_lock = threading.Lock()


def _runs() -> dict[str, Path]:
    out = {}
    for d in (sorted(DATA_PROCESSED.glob("apply_*/*")) + sorted(DATA_PROCESSED.glob("chain_*/*"))
              + sorted(DATA_PROCESSED.glob("explore_*/*")) + sorted(DATA_PROCESSED.glob("iterations/*"))):
        if (d / "assets.parquet").exists():
            out[f"{d.parent.name}/{d.name}"] = d
    return out


class Store:
    def __init__(self):
        self.crs = load_config("sampling")["crs"]["metric"]
        # every manifest (all corridors + zoom); image_ids are unique across them by construction
        files = dict.fromkeys([DATA_RAW / "images" / "manifest.parquet",      # dedupe: images/ matches */ too
                               *sorted(DATA_RAW.glob("*/manifest.parquet")),
                               *sorted((DATA_RAW / "zoom").glob("*_zoom_manifest.parquet"))])
        mans = [pd.read_parquet(p) for p in files if p.exists()]
        m = pd.concat(mans, ignore_index=True)
        assert m.image_id.is_unique, "image_id collision across manifests"
        self.paths = dict(zip(m.image_id.astype(int), m.local_path))
        self.meta = m.set_index("image_id")
        self.zoom_scores = self._zoom_scores()
        self.cache: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}

    def _zoom_scores(self) -> pd.DataFrame:
        """Zoom light boxes from every cached zoom score file (image_id -> box, score)."""
        fs = sorted((DATA_PROCESSED / "cache").glob("zoom_*.parquet"))
        if not fs:
            return pd.DataFrame()
        return pd.concat([pd.read_parquet(f) for f in fs]).drop_duplicates("zoom_image_id", keep="last").set_index("zoom_image_id")

    def run(self, name: str):
        runs = _runs()
        if name not in runs:
            raise KeyError(name)
        if name not in self.cache:
            d = runs[name]
            a = pd.read_parquet(d / "assets.parquet")
            o = pd.read_parquet(d / "observations.parquet").set_index("obs_id", drop=False)
            lon, lat = to_geo(a.x.values, a.y.values, self.crs)
            a["lon"], a["lat"] = lon, lat
            self.cache[name] = (a, o)
        return self.cache[name]

    def _zoom_for(self, name: str, x: float, y: float) -> int:
        corridor = "montpelier_barre" if "barre" in name else "montpelier_main"
        z = self.meta[(self.meta.index >= {"montpelier_main": 2000000, "montpelier_barre": 3000000}[corridor])
                      & (self.meta.index < {"montpelier_main": 3000000, "montpelier_barre": 4000000}[corridor])]
        if z.empty or "target_x" not in z:
            return -1
        d = np.hypot(z.target_x.to_numpy() - x, z.target_y.to_numpy() - y)
        k = int(np.argmin(d))
        return int(z.index[k]) if d[k] <= 3.0 else -1

    def assets(self, name: str) -> list[dict]:
        a, _ = self.run(name)
        cols = ["asset_key", "lat", "lon", "has_luminaire", "luminaire_score", "pole_score", "n_observations",
                "n_panos", "capture_date_min", "capture_date_max"]
        extra = [c for c in ("gmp_status", "gmp_id", "detection_offset_m", "merged_assets") if c in a]
        extra += [c for c in ("zoom_score", "n_lit_sightings") if c in a]
        recs = a[cols + extra].replace({np.nan: None}).to_dict("records")
        for r in recs:
            r["asset_key"] = int(r["asset_key"])
            r["has_luminaire"] = bool(r["has_luminaire"])
        return recs

    def sightings(self, name: str, key: int) -> list[dict]:
        a, o = self.run(name)
        row = a[a.asset_key == key]
        if row.empty:
            raise KeyError(key)
        out = []
        zid = int(row.iloc[0].get("zoom_image_id", -1)) if "zoom_image_id" in row else -1
        if zid <= 0:   # runs without zoom applied: attach the zoom image aimed at this pole, if any
            zid = self._zoom_for(name, float(row.iloc[0].x), float(row.iloc[0].y))
        if zid > 0 and zid in self.paths:
            mm = self.meta.loc[zid]
            z = self.zoom_scores.loc[zid] if zid in self.zoom_scores.index else None
            out.append({"obs_id": f"zoom_{zid}", "image_id": zid, "zoom": True, "pano_id": mm.pano_id,
                        "heading": round(float(mm.heading_deg), 1), "capture_date": mm.capture_date,
                        "pole_box": None, "lum_box": None if z is None else [float(z.zx0), float(z.zy0), float(z.zx1), float(z.zy1)],
                        "pole_score": None, "luminaire_score": None if z is None else round(float(z.zoom_score), 3),
                        "luminaire_query": None if z is None else z.zoom_query, "pole_query": "zoom (FOV 30°)",
                        "range_m": round(float(mm.distance_m), 1), "method": "zoom"})
        members = [m for m in row.iloc[0].member_obs if m in o.index]
        s = o.loc[members].sort_values(["luminaire_score", "pole_score"], ascending=False)
        for r in s.itertuples():
            mm = self.meta.loc[int(r.image_id)]
            out.append({
                "obs_id": r.obs_id, "image_id": int(r.image_id), "pano_id": mm.pano_id,
                "heading": round(float(mm.heading_deg), 1), "capture_date": mm.capture_date,
                "pole_box": [float(r.x0), float(r.y0), float(r.x1), float(r.y1)],
                "lum_box": [float(r.lum_x0), float(r.lum_y0), float(r.lum_x1), float(r.lum_y1)],
                "pole_score": round(float(r.pole_score), 3), "luminaire_score": round(float(r.luminaire_score), 3),
                "luminaire_query": r.luminaire_query, "pole_query": r.pole_query,
                "range_m": None if pd.isna(r.range_m) else round(float(r.range_m), 1), "method": r.method,
            })
        return out


def latest_decisions(run: str | None = None) -> dict:
    out = {}
    if AUDIT.exists():
        for line in AUDIT.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if run is None or r["run"] == run:
                out[(r["run"], r["asset_key"])] = r
    return out


def record(body: dict, store: Store) -> dict:
    run, key, dec = body.get("run"), int(body.get("asset_key")), body.get("decision")
    if dec not in DECISIONS:
        raise ValueError(f"decision must be one of {sorted(DECISIONS)}")
    a, _ = store.run(run)
    if key not in set(a.asset_key.astype(int)):
        raise KeyError(key)
    sl = {str(k): v for k, v in (body.get("sightings") or {}).items() if v in SIGHTING_LABELS}
    pred = bool(a.loc[a.asset_key == key, "has_luminaire"].iloc[0])
    rec = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(), "run": run, "asset_key": key, "decision": dec,
           "predicted_has_luminaire": pred,
           "reviewed_has_luminaire": {"accept": pred, "no_light": False, "has_light": True,
                                      "not_pole": False, "wrong_location": None, "unsure": None}[dec],
           "location_checked": dec == "wrong_location",   # JC reviews the light call, not the position
           "sightings": sl, "note": str(body.get("note") or "")[:500], "reviewer": "JC"}
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    with _lock, open(AUDIT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def make_handler(store: Store):
    page = (HERE / "review.html").read_bytes()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _json(self, obj, code=200):
            b = json.dumps(obj, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path in ("/", "/index.html"):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(page)
                elif u.path == "/api/runs":
                    self._json(list(_runs()))
                elif u.path == "/api/assets":
                    self._json(store.assets(q["run"]))
                elif u.path == "/api/asset":
                    self._json(store.sightings(q["run"], int(q["key"])))
                elif u.path == "/api/decisions":
                    self._json({str(k[1]): v for k, v in latest_decisions(q["run"]).items()})
                elif u.path == "/api/context":
                    self._json(context(store))
                elif u.path.startswith("/img/"):
                    iid = int(u.path.rsplit("/", 1)[1])
                    p = DATA_RAW / store.paths[iid]
                    b = p.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Cache-Control", "max-age=3600")
                    self.end_headers()
                    self.wfile.write(b)
                else:
                    self._json({"error": "not found"}, 404)
            except (KeyError, ValueError) as e:
                self._json({"error": f"bad request: {e}"}, 400)

        def do_POST(self):
            if urlparse(self.path).path != "/api/decision":
                return self._json({"error": "not found"}, 404)
            try:
                n = int(self.headers.get("Content-Length", 0))
                rec = record(json.loads(self.rfile.read(n) or b"{}"), store)
                self._json(rec)
            except (KeyError, ValueError, TypeError) as e:
                self._json({"error": f"bad request: {e}"}, 400)

    return H


def context(store: Store) -> dict:
    """Corridor line + GMP poles for the map (local only)."""
    from src.sampling.corridor import load_corridor
    line, _ = load_corridor("montpelier_main", load_config("sampling"))
    xs, ys = zip(*line.coords)
    lon, lat = to_geo(list(xs), list(ys), store.crs)
    out = {"corridor": [[a, b] for a, b in zip(lat, lon)], "gmp": []}
    try:
        from src.priors import gmp
        g = gmp.load_poles(store.crs)
        glon, glat = to_geo(g.x.values, g.y.values, store.crs)
        out["gmp"] = [{"lat": a, "lon": b, "id": int(i), "use": u} for a, b, i, u in zip(glat, glon, g.gmp_id, g.POLEUSE)]
    except Exception:
        pass
    return out


def serve(port: int = 8765, open_browser: bool = True):
    store = Store()
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(store))
    url = f"http://127.0.0.1:{port}/"
    print(f"review server on {url}  (Ctrl+C to stop; decisions -> {AUDIT.relative_to(DATA_PROCESSED.parent.parent)})")
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    srv.serve_forever()
