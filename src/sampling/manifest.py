"""iter_000: corridor -> sample points -> metadata -> pano dedup -> plan -> download -> manifest.

Planning and downloading are separate calls so the runbook STOP (planned requests
vs. pre-approved 2,500) happens between them.
"""
from __future__ import annotations

import collections
import datetime as dt

import pandas as pd
from tqdm import tqdm

from src.imagery.gsv import GSVClient, ImageKey, billable_requests_this_month
from src.sampling.corridor import interpolate, load_corridor, road_bearing
from src.utils.geo import to_geo, to_metric
from src.utils.hashing import register, sha256_file
from src.utils.io import DATA_RAW

MANIFEST = DATA_RAW / "images" / "manifest.parquet"   # montpelier_main (kept for its registered hash)
PANOS = DATA_RAW / "panos.parquet"
MAIN = "montpelier_main"


def panos_path(corridor: str = MAIN):
    return PANOS if corridor == MAIN else DATA_RAW / corridor / "panos.parquet"


def manifest_path(corridor: str = MAIN):
    return MANIFEST if corridor == MAIN else DATA_RAW / corridor / "manifest.parquet"


def discover_panos(corridor: str, cfg: dict, client: GSVClient) -> tuple[pd.DataFrame, dict]:
    line, corridor_hash = load_corridor(corridor, cfg)
    s = cfg["sampling"]
    pts = interpolate(line, s["interval_m"])
    lon, lat = to_geo(pts[:, 0], pts[:, 1], cfg["crs"]["metric"])
    status = collections.Counter()
    panos: dict[str, dict] = {}
    for la, lo in tqdm(list(zip(lat, lon)), desc="metadata"):
        m = client.metadata(la, lo, s["metadata_radius_m"], s["source"])
        status[m.get("status")] += 1
        if m.get("status") != "OK":
            continue
        pid = m["pano_id"]
        if pid not in panos:
            panos[pid] = {"pano_id": pid, "lat": m["location"]["lat"], "lon": m["location"]["lng"],
                          "capture_date": m.get("date")}
    df = pd.DataFrame(list(panos.values()))
    if df.empty:
        raise RuntimeError(f"no panoramas found; metadata status counts: {dict(status)}")
    x, y = to_metric(df.lon.values, df.lat.values, cfg["crs"]["metric"])
    df["x"], df["y"] = x, y
    df["road_bearing_deg"] = [road_bearing(line, a, b) for a, b in zip(x, y)]
    df["corridor"] = corridor
    df["split"] = "DEV_VAL"  # split is applied at evaluation, never here
    df["capture_age_flag"] = df.capture_date.map(lambda d: _age_years(d) > s["max_capture_age_years"])
    pp = panos_path(corridor)
    pp.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(pp, index=False)
    summary = {
        "corridor": corridor, "corridor_sha256": corridor_hash,
        "corridor_length_m": round(line.length, 1), "sample_points": len(pts),
        "metadata_status": dict(status), "unique_panos": len(df),
        "planned_image_requests": len(df) * len(cfg["images"]["heading_offsets_deg"]),
        "billable_this_month_so_far": billable_requests_this_month(),
        "monthly_free_cap": cfg["budget"]["monthly_free_cap"],
        "max_image_requests": cfg["budget"]["max_image_requests"],
        "capture_years": dict(sorted(collections.Counter(
            str(d)[:4] for d in df.capture_date).items())),
        "panos_older_than_max_age": int(df.capture_age_flag.sum()),
    }
    over = summary["billable_this_month_so_far"] + summary["planned_image_requests"] - summary["monthly_free_cap"]
    summary["estimated_cost_usd"] = round(max(0, over) * cfg["budget"]["price_per_1000_usd"] / 1000, 2)
    return df, summary


def image_keys(panos: pd.DataFrame, cfg: dict) -> list[tuple[str, ImageKey, float]]:
    im = cfg["images"]
    w, h = im["size_px"]
    out = []
    for p in panos.itertuples():
        for off in im["heading_offsets_deg"]:
            hd = round((p.road_bearing_deg + off) % 360.0, 3)
            out.append((p.pano_id, ImageKey(p.pano_id, hd, float(im["pitch_deg"]), float(im["fov_deg"]), w, h), off))
    return out


def download_and_write_manifest(panos: pd.DataFrame, cfg: dict, client: GSVClient,
                                corridor: str = MAIN) -> tuple[pd.DataFrame, str]:
    rows = []
    for pid, key, off in tqdm(image_keys(panos, cfg), desc="images"):
        path, digest, ts = client.fetch_image(key)
        p = panos.loc[panos.pano_id == pid].iloc[0]
        rows.append({
            "pano_id": pid, "pano_lat": p.lat, "pano_lon": p.lon, "capture_date": p.capture_date,
            "road_bearing_deg": p.road_bearing_deg, "heading_offset_deg": off,
            "heading_deg": key.heading, "pitch_deg": key.pitch, "fov_deg": key.fov,
            "width_px": key.width, "height_px": key.height,
            "request_ts": ts or "cached", "file_sha256": digest,
            "local_path": str(path.relative_to(DATA_RAW)),
        })
    man = pd.DataFrame(rows).sort_values(["pano_id", "heading_deg"]).reset_index(drop=True)
    off = int(cfg["corridors"][corridor].get("image_id_offset", 0))   # image_ids unique across corridors
    man.insert(0, "image_id", range(off + 1, off + len(man) + 1))
    mp = manifest_path(corridor)
    mp.parent.mkdir(parents=True, exist_ok=True)
    man.to_parquet(mp, index=False)
    digest = sha256_file(mp)
    register("manifests", corridor, digest)
    return man, digest


def load_manifest(name: str = MAIN) -> tuple[pd.DataFrame, str]:
    from src.utils.hashing import verify
    digest = verify("manifests", name, manifest_path(name))
    return pd.read_parquet(manifest_path(name)), digest


def _age_years(date: str | None) -> float:
    if not date:
        return 99.0
    try:
        y, m = (int(v) for v in str(date)[:7].split("-"))
    except ValueError:
        return 99.0
    now = dt.date.today()
    return (now.year - y) + (now.month - m) / 12.0
