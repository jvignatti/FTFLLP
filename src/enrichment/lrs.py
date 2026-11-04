"""VTrans LRS snapping (post-evaluation). Never modifies asset x/y used for metrics.

Input: a local route layer (GeoJSON/GPKG of VTrans LRS centerlines with a route id field),
downloaded separately. Output: new columns only (lrs_route_id, lrs_measure, side, offset_m).
TomTom (optional) is out of scope for session 1.
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point


def snap_to_lrs(assets: pd.DataFrame, routes_path: str, route_id_field: str, metric_crs: str,
                max_offset_m: float = 50.0) -> pd.DataFrame:
    routes = gpd.read_file(routes_path).to_crs(metric_crs)
    out = assets.copy()
    rid, meas, side, off = [], [], [], []
    sidx = routes.sindex
    for a in assets.itertuples():
        p = Point(a.x, a.y)
        cand = list(sidx.query(p.buffer(max_offset_m)))
        if not cand:
            rid.append(None); meas.append(np.nan); side.append(None); off.append(np.nan)
            continue
        d = [routes.geometry.iloc[i].distance(p) for i in cand]
        k = cand[int(np.argmin(d))]
        line = routes.geometry.iloc[k]
        if line.geom_type == "MultiLineString":
            line = max(line.geoms, key=lambda g: g.distance(p) * -1)
        s = line.project(p)
        q0, q1 = line.interpolate(max(0, s - 1)), line.interpolate(min(line.length, s + 1))
        cross = (q1.x - q0.x) * (p.y - q0.y) - (q1.y - q0.y) * (p.x - q0.x)
        rid.append(routes[route_id_field].iloc[k]); meas.append(s)
        side.append("left" if cross > 0 else "right"); off.append(float(min(d)))
    out["lrs_route_id"], out["lrs_measure"], out["side"], out["offset_m"] = rid, meas, side, off
    assert np.allclose(out.x, assets.x) and np.allclose(out.y, assets.y)  # enrichment never moves assets
    return out
