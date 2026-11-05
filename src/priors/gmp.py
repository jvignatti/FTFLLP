"""Green Mountain Power pole + line layers (VCGI open data) as a pipeline PRIOR / verifier (OD-010, JC 2026-11-04).

GMP is a pipeline INPUT. It therefore can never be ground truth: GT must come from
aerial (VCGI ortho), field, posted references or gsv_visual, never copied from GMP.

Only features within `buffer_m` of the corridor are fetched. Files live in data/raw/priors/
(gitignored) and are hashed in data/raw/file_hashes.json under "priors".
"""
from __future__ import annotations

import json

import geopandas as gpd
import requests
from shapely.geometry import shape

from src.utils.hashing import register, sha256_file, verify
from src.utils.io import DATA_RAW

POLES_URL = ("https://services1.arcgis.com/BkFxaEFNwHqX3tAw/arcgis/rest/services/"
             "FS_VCGI_OPENDATA_Utility_GMP_Poles_point_SP_v1/FeatureServer/0/query")
LINES_URL = ("https://services1.arcgis.com/BkFxaEFNwHqX3tAw/arcgis/rest/services/"
             "Utility_GMP_Distribution_line/FeatureServer/0/query")
PRIORS = DATA_RAW / "priors"
FILES = {"gmp_poles": PRIORS / "gmp_poles.geojson", "gmp_lines": PRIORS / "gmp_lines.geojson"}
POLE_FIELDS = "OBJECTID,POLETAG,LOCATIONID,OWNER,POLEHEIGHT,CLASS,POLEMAT,POLEUSE,INSTALLDAT,DATEMOD"


def _query(url: str, polygon_sp, out_fields: str) -> list[dict]:
    """All features intersecting a polygon given in EPSG:32145; geometry returned in 4326."""
    geom = {"rings": [list(map(list, polygon_sp.exterior.coords))], "spatialReference": {"wkid": 32145}}
    feats, offset = [], 0
    while True:
        r = requests.post(url, data={
            "geometry": json.dumps(geom), "geometryType": "esriGeometryPolygon", "inSR": 32145,
            "spatialRel": "esriSpatialRelIntersects", "outFields": out_fields, "outSR": 4326,
            "returnGeometry": "true", "f": "geojson", "resultOffset": offset, "resultRecordCount": 1000,
        }, timeout=60)
        r.raise_for_status()
        d = r.json()
        if "error" in d:
            raise RuntimeError(d["error"])
        feats += d.get("features", [])
        if not d.get("properties", {}).get("exceededTransferLimit") and not d.get("exceededTransferLimit"):
            break
        offset += 1000
    return feats


def fetch(line_sp, buffer_m: float) -> dict[str, int]:
    """Download GMP poles + lines within buffer_m of the corridor; write, hash, register."""
    poly = line_sp.buffer(buffer_m).simplify(1.0)
    PRIORS.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, url, fields in (("gmp_poles", POLES_URL, POLE_FIELDS), ("gmp_lines", LINES_URL, "*")):
        feats = _query(url, poly, fields)
        FILES[name].write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
        register("priors", name, sha256_file(FILES[name]))
        out[name] = len(feats)
    return out


def load_poles(metric_crs: str) -> gpd.GeoDataFrame:
    verify("priors", "gmp_poles", FILES["gmp_poles"])
    g = gpd.read_file(FILES["gmp_poles"]).to_crs(metric_crs)
    g["gmp_id"] = g.OBJECTID.astype(int)
    g["x"], g["y"] = g.geometry.x, g.geometry.y
    return g


def load_lines(metric_crs: str) -> gpd.GeoDataFrame:
    verify("priors", "gmp_lines", FILES["gmp_lines"])
    return gpd.read_file(FILES["gmp_lines"]).to_crs(metric_crs)


__all__ = ["fetch", "load_poles", "load_lines", "FILES", "shape"]
