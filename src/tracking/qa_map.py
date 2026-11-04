"""QA map of predicted assets with best-image thumbnails — NO GT points (runbook Step 3.6).

Output goes to data/processed/qa/ (gitignored): it contains GSV-derived coordinates and imagery.
"""
from __future__ import annotations

import base64
import io

import folium
import pandas as pd
from PIL import Image

from src.utils.geo import to_geo
from src.utils.io import DATA_PROCESSED, DATA_RAW


def _thumb(path, bbox) -> str:
    im = Image.open(path).convert("RGB")
    x0, y0, x1, y1 = bbox
    pad = max(40, (x1 - x0) * 2)
    im = im.crop((max(0, x0 - pad), max(0, y0 - 20), min(im.width, x1 + pad), min(im.height, y1 + 20)))
    im.thumbnail((220, 300))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return base64.b64encode(b.getvalue()).decode()


def write_qa_map(iter_id: str, assets: pd.DataFrame, obs: pd.DataFrame, manifest: pd.DataFrame,
                 panos: pd.DataFrame, crs: str, line=None) -> str:
    out = DATA_PROCESSED / "qa" / f"{iter_id}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    plon, plat = to_geo(panos.x.values, panos.y.values, crs)
    fmap = folium.Map(location=[float(plat.mean()), float(plon.mean())], zoom_start=15, max_zoom=21,
                      tiles="OpenStreetMap")
    if line is not None:
        lx, ly = zip(*line.coords)
        llon, llat = to_geo(list(lx), list(ly), crs)
        folium.PolyLine(list(zip(llat, llon)), color="#555", weight=2, opacity=0.6).add_to(fmap)
    pg = folium.FeatureGroup("panos", show=False)
    for la, lo, pid in zip(plat, plon, panos.pano_id):
        folium.CircleMarker([la, lo], radius=2, color="#888", fill=True, tooltip=pid).add_to(pg)
    pg.add_to(fmap)
    paths = manifest.set_index("image_id").local_path
    best_det = obs.sort_values("pole_score", ascending=False).drop_duplicates("image_id").set_index("image_id")
    lit, unlit = folium.FeatureGroup("has_luminaire"), folium.FeatureGroup("pole only")
    for a in assets.itertuples():
        lon, lat = to_geo(a.x, a.y, crs)
        html = (f"<b>asset {a.asset_key}</b><br>lum {a.luminaire_score:.2f} | pole {a.pole_score:.2f}<br>"
                f"obs {a.n_observations} / panos {a.n_panos} / tri {a.n_triangulated}<br>"
                f"dates {a.capture_date_min}–{a.capture_date_max}")
        if a.best_image_id in best_det.index:
            d = best_det.loc[a.best_image_id]
            try:
                html += f"<br><img src='data:image/jpeg;base64,{_thumb(DATA_RAW / paths[a.best_image_id], [d.x0, d.y0, d.x1, d.y1])}'>"
            except Exception:
                pass
        folium.CircleMarker([lat, lon], radius=5, color="#e8a200" if a.has_luminaire else "#3070c0",
                            fill=True, fill_opacity=0.9, popup=folium.Popup(html, max_width=260)
                            ).add_to(lit if a.has_luminaire else unlit)
    lit.add_to(fmap)
    unlit.add_to(fmap)
    folium.LayerControl().add_to(fmap)
    fmap.save(str(out))
    return str(out)
