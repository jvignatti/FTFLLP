"""Corridor loading, interpolation and road bearing. The corridor comes from JC; never drawn here."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import linemerge

from src.utils.geo import bearing_deg
from src.utils.hashing import verify
from src.utils.io import REPO_ROOT


def load_corridor(name: str, sampling_cfg: dict) -> tuple[LineString, str]:
    """Return (line in metric CRS, sha256). Refuses an unregistered or changed file."""
    rel = sampling_cfg["corridors"][name]["file"]
    path = REPO_ROOT / rel
    if not path.exists():
        raise FileNotFoundError(f"{rel} missing — JC exports it from ArcGIS (hard blocker 1)")
    digest = verify("corridors", name, path)
    gdf = gpd.read_file(path)
    if gdf.crs is None or gdf.crs.to_epsg() != 4326:
        raise ValueError("corridor must be EPSG:4326")
    gdf = gdf.to_crs(sampling_cfg["crs"]["metric"])
    geom = gdf.geometry.union_all() if len(gdf) > 1 else gdf.geometry.iloc[0]
    if isinstance(geom, MultiLineString):
        geom = linemerge(geom)
    if not isinstance(geom, LineString):
        raise ValueError("corridor must merge into a single polyline in travel order")
    return geom, digest


def interpolate(line: LineString, interval_m: float) -> np.ndarray:
    """Points every interval_m along the line, including both ends. Returns (N, 2)."""
    d = np.arange(0.0, line.length, interval_m)
    d = np.append(d, line.length)
    return np.array([line.interpolate(x).coords[0] for x in d])


def road_bearing(line: LineString, x: float, y: float, window_m: float = 10.0) -> float:
    """Bearing of the corridor (travel order) at the nearest point to (x, y)."""
    s = line.project(Point(x, y))
    a = line.interpolate(max(0.0, s - window_m / 2))
    b = line.interpolate(min(line.length, s + window_m / 2))
    return bearing_deg(b.x - a.x, b.y - a.y)


def offset_from_line(line: LineString, x: float, y: float) -> float:
    return line.distance(Point(x, y))


def corridor_path(name: str, sampling_cfg: dict) -> Path:
    return REPO_ROOT / sampling_cfg["corridors"][name]["file"]
