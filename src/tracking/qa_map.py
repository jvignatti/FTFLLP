"""QA map of predicted assets with best-image thumbnails — NO GT points (runbook Step 3.6).

Output goes to data/processed/qa/ (gitignored): it contains GSV-derived coordinates and imagery.
"""
from __future__ import annotations

import base64
import io

import folium
import pandas as pd
from PIL import Image, ImageDraw

from src.utils.geo import to_geo
from src.utils.io import DATA_PROCESSED, DATA_RAW


BASEMAPS = [
    ("VCGI orthophoto (latest)",
     "https://maps.vcgi.vermont.gov/arcgis/rest/services/EGC_services/IMG_VCGI_CLR_WM_CACHE/ImageServer/tile/{z}/{y}/{x}",
     "Imagery: VCGI / State of Vermont", 19),
    ("Esri World Imagery",
     "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
     "Tiles &copy; Esri — Esri, Maxar, Earthstar Geographics, GIS User Community", 19),
    ("CARTO streets",
     "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png",
     "&copy; OpenStreetMap contributors &copy; CARTO", 20),
]


def _google_links(lat: float, lon: float) -> str:
    """Official Google Maps URLs (open in a new tab; no key, no tiles embedded)."""
    q = f"{lat:.6f},{lon:.6f}"
    return (f"<a href='https://www.google.com/maps/search/?api=1&query={q}' target='_blank'>Google Maps</a> · "
            f"<a href='https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={q}' target='_blank'>Street View here</a>")


def _thumb(path, bbox) -> str:
    im = Image.open(path).convert("RGB")
    x0, y0, x1, y1 = bbox
    ImageDraw.Draw(im).rectangle([x0, y0, x1, y1], outline=(255, 0, 255), width=2)
    pad = max(40, (x1 - x0) * 2)
    im = im.crop((max(0, x0 - pad), max(0, y0 - 20), min(im.width, x1 + pad), min(im.height, y1 + 20)))
    im.thumbnail((220, 300))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return base64.b64encode(b.getvalue()).decode()


def write_qa_map(iter_id: str, assets: pd.DataFrame, obs: pd.DataFrame, manifest: pd.DataFrame,
                 panos: pd.DataFrame, crs: str, line=None, gmp_poles: pd.DataFrame | None = None) -> str:
    out = DATA_PROCESSED / "qa" / f"{iter_id}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    plon, plat = to_geo(panos.x.values, panos.y.values, crs)
    fmap = folium.Map(location=[float(plat.mean()), float(plon.mean())], zoom_start=16, max_zoom=21, tiles=None)
    # Basemaps usable from a local file (OSM's tile servers refuse requests without a referer).
    for name, url, attr, native in BASEMAPS:
        folium.TileLayer(url, name=name, attr=attr, max_zoom=21, max_native_zoom=native,
                         show=(name == BASEMAPS[0][0])).add_to(fmap)
    if line is not None:
        lx, ly = zip(*line.coords)
        llon, llat = to_geo(list(lx), list(ly), crs)
        folium.PolyLine(list(zip(llat, llon)), color="#555", weight=2, opacity=0.6).add_to(fmap)
    pg = folium.FeatureGroup("panos", show=False)
    for la, lo, pid in zip(plat, plon, panos.pano_id):
        folium.CircleMarker([la, lo], radius=2, color="#888", fill=True, tooltip=pid).add_to(pg)
    pg.add_to(fmap)
    if gmp_poles is not None and len(gmp_poles):
        gg = folium.FeatureGroup("GMP poles (prior, OD-010)")
        glon, glat = to_geo(gmp_poles.x.values, gmp_poles.y.values, crs)
        for la, lo, r in zip(glat, glon, gmp_poles.itertuples()):
            folium.RegularPolygonMarker([la, lo], number_of_sides=4, radius=6, color="#111", weight=2,
                                        fill=False, tooltip=f"GMP {r.gmp_id} {r.POLEUSE} {r.POLEMAT or ''} h{r.POLEHEIGHT}"
                                        ).add_to(gg)
        gg.add_to(fmap)
    paths = manifest.set_index("image_id").local_path
    by_obs = obs.set_index("obs_id")
    lit, unlit = folium.FeatureGroup("has_luminaire"), folium.FeatureGroup("pole only")
    for a in assets.itertuples():
        lon, lat = to_geo(a.x, a.y, crs)
        html = (f"<b>asset {a.asset_key}</b><br>lum {a.luminaire_score:.2f} | pole {a.pole_score:.2f}<br>"
                f"obs {a.n_observations} / panos {a.n_panos} / tri {a.n_triangulated}<br>"
                f"dates {a.capture_date_min}–{a.capture_date_max}<br>{_google_links(lat, lon)}")
        members = by_obs.loc[[m for m in a.member_obs if m in by_obs.index]]
        if len(members):
            d = members.sort_values("pole_score", ascending=False).iloc[0]   # this asset's own best sighting
            try:
                img = _thumb(DATA_RAW / paths[d.image_id], [d.x0, d.y0, d.x1, d.y1])
                html += f"<br><img src='data:image/jpeg;base64,{img}'><br><small>image {int(d.image_id)}</small>"
            except Exception:
                pass
        status = getattr(a, "gmp_status", None)
        if isinstance(status, str):
            html += f"<br><b>GMP:</b> {status}" + (f" (pole {a.gmp_id}, {a.merged_assets} merged, detections {a.detection_offset_m} m off)" if a.gmp_id >= 0 else "")
        folium.CircleMarker([lat, lon], radius=5, color="#e8a200" if a.has_luminaire else "#3070c0",
                            weight=3 if status == "challenge" else 1,
                            fill=True, fill_opacity=0.9, popup=folium.Popup(html, max_width=260)
                            ).add_to(lit if a.has_luminaire else unlit)
    lit.add_to(fmap)
    unlit.add_to(fmap)
    folium.LayerControl().add_to(fmap)
    fmap.save(str(out))
    return str(out)
