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
import secrets
from http.cookies import SimpleCookie, CookieError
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
DECISIONS = {"accept", "no_light", "has_light", "not_pole", "wrong_location", "unsure", "skip",
             "match_yes", "match_no"}
SIGHTING_LABELS = {"light", "no_light", "unsure", ""}
_lock = threading.Lock()


def _runs() -> dict[str, Path]:
    out = {}
    for d in (sorted(DATA_PROCESSED.glob("apply_*/*")) + sorted(DATA_PROCESSED.glob("chain_*/*"))
              + sorted(DATA_PROCESSED.glob("explore_*/*")) + sorted(DATA_PROCESSED.glob("iterations/*"))
              + sorted(DATA_PROCESSED.glob("benchmark/*/*")) + sorted(DATA_PROCESSED.glob("labelsets/*"))):
        if (d / "assets.parquet").exists():
            key = f"{d.parent.name}/{d.name}"
            if d.parent.parent.name == "benchmark":          # benchmark/B1/label_set
                key = f"benchmark/{key}"
            out[key] = d
    return out


class Store:
    def __init__(self):
        self.crs = load_config("sampling")["crs"]["metric"]
        # every manifest (all corridors + zoom); image_ids are unique across them by construction
        files = dict.fromkeys([DATA_RAW / "images" / "manifest.parquet",      # dedupe: images/ matches */ too
                               *sorted(DATA_RAW.glob("*/manifest.parquet")),
                               *sorted((DATA_RAW / "zoom").glob("*_zoom*_manifest.parquet"))])
        mans = [pd.read_parquet(p) for p in files if p.exists()]
        m = pd.concat(mans, ignore_index=True)
        assert m.image_id.is_unique, "image_id collision across manifests"
        self.paths = dict(zip(m.image_id.astype(int), m.local_path))
        self.meta = m.set_index("image_id")
        self.zoom_scores = self._zoom_scores()
        self.cache: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}
        self.blind: dict[str, bool] = {}
        self.binary: dict[str, bool] = {}
        self.match: dict[str, bool] = {}
        self.corridor: dict[str, str] = {}
        self.zoff = load_config("sampling")["zoom"]["image_id_offset"]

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
            self.blind[name] = (d / "blind.flag").exists()
            self.binary[name] = (d / "binary.flag").exists()
            self.match[name] = (d / "match.flag").exists()
            cf = d / "corridor.txt"
            self.corridor[name] = cf.read_text().strip() if cf.exists() else (
                "montpelier_barre" if "barre" in name else "montpelier_main")
        return self.cache[name]

    def _zoom_for(self, name: str, x: float, y: float) -> int:
        off = self.zoff.get(self.corridor.get(name, ""))
        if off is None or "target_x" not in self.meta:
            return -1
        ranges = [(off + 2000000, off + 3000000), (off, off + 1000000)]       # re-aimed first, then map-aimed
        if not self.blind.get(name):
            ranges = ranges[::-1]
        for lo, hi in ranges:
            z = self.meta[(self.meta.index > lo) & (self.meta.index < hi)]
            if z.empty:
                continue
            d = np.hypot(z.target_x.to_numpy() - x, z.target_y.to_numpy() - y)
            k = int(np.argmin(d))
            if d[k] <= 3.0:
                return int(z.index[k])
        return -1

    def _gmp_only_views(self, name: str, x: float, y: float, n: int = 2) -> list[dict]:
        """For candidates with no detection (GMP-only): 90-degree images that look at the pole, with the
        pole's projected position drawn as a line (camera model; no detection box exists)."""
        import math
        from src.geolocation.camera import focal_px
        from src.sampling.manifest import panos_path
        from src.utils.geo import bearing_deg, wrap180
        pz = pd.read_parquet(panos_path(self.corridor.get(name)))
        d = np.hypot(pz.x.to_numpy() - x, pz.y.to_numpy() - y)
        out = []
        # OD-021: prefer views 8-20 m from the pole (closest to 12 m), then any 3-30 m view
        order = sorted(np.flatnonzero(d <= 30), key=lambda i: (not (8 <= d[i] <= 20), abs(d[i] - 12)))
        for k in order[:12]:
            if len(out) >= n or d[k] < 3 or d[k] > 30:
                continue
            pn = pz.iloc[int(k)]
            imgs = self.meta[(self.meta.pano_id == pn.pano_id) & (self.meta.fov_deg > 60)]
            if imgs.empty:
                continue
            az = bearing_deg(x - pn.x, y - pn.y)
            rel = imgs.heading_deg.map(lambda hd: abs(wrap180(az - hd)))
            iid = int(rel.idxmin())
            im = imgs.loc[iid]
            ra = wrap180(az - im.heading_deg)
            if abs(ra) >= im.fov_deg / 2:
                continue
            f = focal_px(int(im.width_px), float(im.fov_deg))
            th, an, rr = math.radians(float(im.pitch_deg)), math.radians(ra), float(d[k])

            def proj(dz):
                right, fwd, up = rr * math.sin(an), rr * math.cos(an), dz
                zc = fwd * math.cos(th) + up * math.sin(th)
                yc = up * math.cos(th) - fwd * math.sin(th)
                return [float(im.width_px) / 2 + f * right / zc, float(im.height_px) / 2 - f * yc / zc]
            out.append({"obs_id": f"gmp_{iid}", "image_id": iid, "pano_id": pn.pano_id,
                        "heading": round(float(im.heading_deg), 1), "capture_date": im.capture_date,
                        "pole_box": None, "lum_box": None, "pole_line": [proj(-2.0), proj(7.0)],
                        "pole_score": None, "luminaire_score": None, "luminaire_query": None,
                        "pole_query": "GMP pole, no detection: magenta line = expected pole position",
                        "range_m": round(rr, 1), "method": "gmp_only"})
        return out

    def assets(self, name: str) -> list[dict]:
        a, _ = self.run(name)
        cols = ["asset_key", "lat", "lon", "has_luminaire", "luminaire_score", "pole_score", "n_observations",
                "n_panos", "capture_date_min", "capture_date_max"]
        extra = [c for c in ("gmp_status", "gmp_id", "detection_offset_m", "merged_assets") if c in a]
        extra += [c for c in ("zoom_score", "n_lit_sightings") if c in a]
        recs = a[cols + extra].replace({np.nan: None}).to_dict("records")
        blind = self.blind.get(name, False)
        src = dict(zip(a.asset_key.astype(int), a["candidate_source"])) if "candidate_source" in a else {}
        for r in recs:
            r["asset_key"] = int(r["asset_key"])
            r["has_luminaire"] = bool(r["has_luminaire"])
            r["candidate_source"] = src.get(r["asset_key"], "predicted")
            if blind:      # prediction-blind labelling (OD-020): no call, no scores, no verifier status
                for k in ("has_luminaire", "luminaire_score", "zoom_score", "n_lit_sightings", "gmp_status",
                          "detection_offset_m", "pole_score"):
                    r[k] = None
                r["blind"] = True
                r["binary"] = self.binary.get(name, False)
                r["match"] = self.match.get(name, False)
        return recs

    def representative(self, name: str, key: int) -> dict | None:
        """The single picture JC labels in blind mode: the pole's best 90-degree sighting (highest pole score
        among sightings 8-20 m away, else highest overall) with its pole box; for GMP-only candidates the
        nearest view with the projected pole line. Deterministic, so the label is tied to one object."""
        a, o = self.run(name)
        row = a[a.asset_key == key]
        if row.empty:
            raise KeyError(key)
        if "rep_image_id" in row and not pd.isna(row.iloc[0].rep_image_id):    # OD-021 snapped GMP pole
            iid = int(row.iloc[0].rep_image_id)
            mm = self.meta.loc[iid]
            card = {"obs_id": f"gmp_{int(key)}", "image_id": iid, "pano_id": mm.pano_id,
                    "heading": round(float(mm.heading_deg), 1), "capture_date": mm.capture_date,
                    "pole_box": json.loads(row.iloc[0].rep_box), "lum_box": None, "pole_score": None,
                    "luminaire_score": None, "luminaire_query": None,
                    "pole_query": "Label the pole in the MAGENTA box: light or no light",
                    "range_m": float(row.iloc[0].rep_range_m), "method": "gmp_snapped"}
            if self.match.get(name):                   # match pass: also show where GMP says the pole is
                v = self._gmp_only_views(name, float(row.iloc[0].x), float(row.iloc[0].y), n=1)
                if v and v[0]["image_id"] == iid:
                    card["pole_line"] = v[0]["pole_line"]
                    card["pole_line_color"] = "#00c8ff"
                card["pole_query"] = "Is the MAGENTA box on the pole the CYAN line points to?"
            return card
        members = [m for m in row.iloc[0].member_obs if m in o.index]
        if not members:
            v = self._gmp_only_views(name, float(row.iloc[0].x), float(row.iloc[0].y), n=1)
            return v[0] if v else None
        s = o.loc[members].reset_index(drop=True).copy()
        s["_in"] = s.range_m.between(8, 20)
        r = s.sort_values(["_in", "pole_score", "obs_id"], ascending=[False, False, True]).iloc[0]
        mm = self.meta.loc[int(r.image_id)]
        return {"obs_id": r.obs_id, "image_id": int(r.image_id), "pano_id": mm.pano_id,
                "heading": round(float(mm.heading_deg), 1), "capture_date": mm.capture_date,
                "pole_box": [float(r.x0), float(r.y0), float(r.x1), float(r.y1)], "lum_box": None,
                "pole_score": None, "luminaire_score": None, "luminaire_query": None,
                "pole_query": "Label the object in the MAGENTA box",
                "range_m": None if pd.isna(r.range_m) else round(float(r.range_m), 1), "method": "representative"}

    def sightings(self, name: str, key: int) -> list[dict]:
        a, o = self.run(name)
        row = a[a.asset_key == key]
        if row.empty:
            raise KeyError(key)
        if self.blind.get(name):                       # blind labelling: one picture, one object
            r1 = self.representative(name, key)
            return [r1] if r1 else []
        out = []
        zraw = row.iloc[0].get("zoom_image_id", -1) if "zoom_image_id" in row else -1
        zid = -1 if pd.isna(zraw) else int(zraw)          # GMP-only candidates have no pipeline zoom (NaN)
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
        if not members:
            out += self._gmp_only_views(name, float(row.iloc[0].x), float(row.iloc[0].y))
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
        if self.blind.get(name):
            for c in out:
                c["lum_box"] = None
                c["luminaire_score"] = None
                c["luminaire_query"] = None
                c["pole_score"] = None
        return out


def _audit_file(run: str | None):
    """Blind benchmark runs write to the exam store outside the repo (location known only to src/evaluation)."""
    if run and (run.startswith("benchmark/") or run.startswith("labelsets/")):
        from src.evaluation.run import label_intake_file
        return label_intake_file(run)
    return AUDIT


def latest_decisions(run: str | None = None) -> dict:
    out = {}
    f = _audit_file(run)
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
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
    blind = store.blind.get(run, False)
    pred = None if blind else bool(a.loc[a.asset_key == key, "has_luminaire"].iloc[0])
    rec = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(), "run": run, "asset_key": key, "decision": dec,
           "predicted_has_luminaire": pred,
           "blind": blind,
           "label_target": ({k: v for k, v in (store.representative(run, key) or {}).items()
                             if k in ("image_id", "pole_box", "pole_line", "method")} if blind else None),
           "reviewed_has_luminaire": {"accept": pred, "no_light": False, "has_light": True,
                                      "not_pole": False, "wrong_location": None, "unsure": None, "skip": None,
                                      "match_yes": None, "match_no": None}[dec],
           "right_pole": {"match_yes": True, "match_no": False}.get(dec),
           "location_checked": dec == "wrong_location",   # JC reviews the light call, not the position
           "sightings": sl, "note": str(body.get("note") or "")[:500], "reviewer": "JC"}
    f_out = _audit_file(run)
    f_out.parent.mkdir(parents=True, exist_ok=True)
    with _lock, open(f_out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def make_handler(store: Store, access_token: str | None = None):
    access_token = access_token or secrets.token_urlsafe(32)
    page = (HERE / "review.html").read_bytes()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            super().end_headers()

        def _host_ok(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def _authorized(self):
            try:
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                token = cookie.get("ftfllp_access")
                return token is not None and secrets.compare_digest(token.value, access_token)
            except (CookieError, TypeError):
                return False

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
            if not self._host_ok():
                return self._json({"error": "forbidden"}, 403)
            if u.path == "/" and "access" in q:
                if not secrets.compare_digest(q["access"].encode(), access_token.encode()):
                    return self._json({"error": "forbidden"}, 403)
                self.send_response(303)
                self.send_header("Set-Cookie", f"ftfllp_access={access_token}; Path=/; HttpOnly; SameSite=Strict")
                self.send_header("Location", "/")
                self.end_headers()
                return
            if not self._authorized():
                return self._json({"error": "forbidden"}, 403)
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
                    p = (DATA_RAW / store.paths[iid]).resolve()
                    if not p.is_relative_to(DATA_RAW.resolve()) or p.suffix.lower() not in (".jpg", ".jpeg"):
                        return self._json({"error": "forbidden"}, 403)
                    b = p.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.end_headers()
                    self.wfile.write(b)
                else:
                    self._json({"error": "not found"}, 404)
            except (KeyError, ValueError, OSError):
                self._json({"error": "bad request"}, 400)

        def do_POST(self):
            if not self._host_ok() or not self._authorized():
                return self._json({"error": "forbidden"}, 403)
            if self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
                return self._json({"error": "forbidden"}, 403)
            if self.headers.get_content_type() != "application/json":
                return self._json({"error": "JSON required"}, 415)
            if urlparse(self.path).path != "/api/decision":
                return self._json({"error": "not found"}, 404)
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not 0 < n <= 65536:
                    return self._json({"error": "invalid body size"}, 413)
                body = json.loads(self.rfile.read(n))
                if not isinstance(body, dict):
                    return self._json({"error": "JSON object required"}, 400)
                rec = record(body, store)
                self._json(rec)
            except (KeyError, ValueError, TypeError, AttributeError):
                self._json({"error": "bad request"}, 400)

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
    access_token = secrets.token_urlsafe(32)
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(store, access_token))
    url = f"http://127.0.0.1:{srv.server_port}/?access={access_token}"
    print(f"review server on {url}  (Ctrl+C to stop; decisions -> {AUDIT.relative_to(DATA_PROCESSED.parent.parent)})")
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    srv.serve_forever()
