"""PostGIS IO. DSN from FTFLLP_PG_DSN only; never hardcoded or logged."""
from __future__ import annotations

import os

import pandas as pd

from src.utils.geo import to_geo
from src.utils.io import REPO_ROOT

DSN_ENV = "FTFLLP_PG_DSN"


def dsn() -> str | None:
    return os.environ.get(DSN_ENV)


def connect():
    import psycopg
    d = dsn()
    if not d:
        raise RuntimeError(f"{DSN_ENV} is not set")
    return psycopg.connect(d)


def apply_schema() -> str:
    sql = (REPO_ROOT / "db" / "schema.sql").read_text(encoding="utf-8")
    with connect() as c:
        exists = c.execute("SELECT to_regclass('public.panoramas')").fetchone()[0]
        if not exists:
            c.execute(sql)
        return c.execute("SELECT postgis_full_version()").fetchone()[0]


def _pt(lon, lat) -> str:
    return f"SRID=4326;POINT({lon:.8f} {lat:.8f})"


def write_panos_images(panos: pd.DataFrame, manifest: pd.DataFrame) -> None:
    with connect() as c, c.cursor() as cur:
        for p in panos.itertuples():
            cur.execute("""INSERT INTO panoramas (pano_id, corridor, split, capture_date, road_bearing_deg, geom)
                           VALUES (%s,%s,%s,%s,%s,ST_GeomFromEWKT(%s)) ON CONFLICT (pano_id) DO NOTHING""",
                        (p.pano_id, p.corridor, p.split, p.capture_date, p.road_bearing_deg, _pt(p.lon, p.lat)))
        for m in manifest.itertuples():
            cur.execute("""INSERT INTO images (image_id, pano_id, heading_deg, pitch_deg, fov_deg, width_px, height_px,
                           file_sha256, local_path) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                        (m.image_id, m.pano_id, m.heading_deg, m.pitch_deg, m.fov_deg, m.width_px, m.height_px,
                         m.file_sha256, m.local_path))
        cur.execute("SELECT setval('images_image_id_seq', GREATEST((SELECT max(image_id) FROM images), 1))")


def write_iteration(iter_id: str, obs: pd.DataFrame, assets: pd.DataFrame, crs: str) -> dict[int, int]:
    """Replace this iter's detections/observations/assets (re-runs are logged, not appended)."""
    with connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM asset_observations WHERE asset_id IN (SELECT asset_id FROM assets WHERE iter_id=%s)", (iter_id,))
        cur.execute("DELETE FROM assets WHERE iter_id=%s", (iter_id,))
        cur.execute("DELETE FROM observations WHERE iter_id=%s", (iter_id,))
        cur.execute("DELETE FROM detections WHERE iter_id=%s", (iter_id,))
        obs_db, asset_ids = {}, {}
        for o in obs.itertuples():
            cur.execute("""INSERT INTO detections (iter_id, image_id, stage, query, score, bbox_px, base_px)
                           VALUES (%s,%s,'pole',%s,%s,%s,%s) RETURNING detection_id""",
                        (iter_id, o.image_id, o.pole_query, o.pole_score, [o.x0, o.y0, o.x1, o.y1], [o.base_u, o.base_v]))
            pid = cur.fetchone()[0]
            cur.execute("""INSERT INTO detections (iter_id, image_id, stage, parent_id, query, score, bbox_px)
                           VALUES (%s,%s,'luminaire',%s,%s,%s,%s)""",
                        (iter_id, o.image_id, pid, o.luminaire_query, o.luminaire_score,
                         [o.lum_x0, o.lum_y0, o.lum_x1, o.lum_y1]))
            if o.method == "none":
                continue
            lon, lat = to_geo(o.x, o.y, crs)
            cur.execute("""INSERT INTO observations (iter_id, pole_detection_id, method, range_m, azimuth_deg,
                           luminaire_score, geom) VALUES (%s,%s,%s,%s,%s,%s,ST_GeomFromEWKT(%s)) RETURNING observation_id""",
                        (iter_id, pid, o.method, None if pd.isna(o.range_m) else o.range_m, o.azimuth_deg,
                         o.luminaire_score, _pt(lon, lat)))
            obs_db[o.obs_id] = cur.fetchone()[0]
        for a in assets.itertuples():
            lon, lat = to_geo(a.x, a.y, crs)
            cur.execute("""INSERT INTO assets (iter_id, has_luminaire, luminaire_count, luminaire_score, pole_score,
                           n_observations, n_panos, capture_date_min, capture_date_max, best_image_id, geom)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,ST_GeomFromEWKT(%s)) RETURNING asset_id""",
                        (iter_id, a.has_luminaire, a.luminaire_count, a.luminaire_score, a.pole_score,
                         a.n_observations, a.n_panos, a.capture_date_min, a.capture_date_max, a.best_image_id, _pt(lon, lat)))
            aid = cur.fetchone()[0]
            asset_ids[int(a.asset_key)] = aid
            for ob in a.member_obs:
                if ob in obs_db:
                    cur.execute("INSERT INTO asset_observations VALUES (%s,%s)", (aid, obs_db[ob]))
    return asset_ids
