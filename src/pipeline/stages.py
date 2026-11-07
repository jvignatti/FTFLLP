"""Pipeline stages for one config: detections (cached) -> base pixel -> geolocation -> dedup.

Never imports ground truth. Detection outputs are cached by a key of everything that
affects them, so iterations that change only geolocation/dedup/threshold reuse them.
"""
from __future__ import annotations

import copy

import pandas as pd

from src.dedup.dbscan import consolidate
from src.geolocation.locate import geolocate
from src.utils.hashing import sha256_obj
from src.utils.io import CONFIG_DIR, DATA_PROCESSED, cache_lookup, load_all_configs

import yaml

CACHE = DATA_PROCESSED / "cache"


def effective_configs() -> dict:
    """Base config/*.yaml + accepted overrides, applied in order."""
    from src.utils.io import set_dotted
    cfgs = load_all_configs()
    with open(CONFIG_DIR / "accepted_overrides.yaml", encoding="utf-8") as f:
        ov = (yaml.safe_load(f) or {}).get("overrides") or []
    for o in ov:
        cfgs = set_dotted(cfgs, o["key"], o["value"])
    return cfgs


def detection_key(cfgs: dict, manifest_hash: str) -> str:
    d = copy.deepcopy(cfgs["detection"]["level_1"])
    d["stage_2_luminaire"].pop("luminaire_threshold", None)   # applied at dedup, not detection
    for node in (d["stage_1_pole"], d["stage_2_luminaire"], d["stage_2_luminaire"].get("crop", {})):
        for k in [k for k, v in node.items() if v is None or v == []]:   # switches left "off" don't change
            node.pop(k)                                                    # the key: iter_001's cache stays valid
    return sha256_obj({"l1": d, "seed": cfgs["detection"]["random_seed"], "manifest": manifest_hash})


def get_detections(cfgs: dict, manifest: pd.DataFrame, manifest_hash: str) -> tuple[pd.DataFrame, str]:
    from src.detection.owlv2 import run_detection
    key = detection_key(cfgs, manifest_hash)
    p = cache_lookup(f"det_{key}.parquet")
    if p.exists():
        return pd.read_parquet(p), key
    det = run_detection(manifest, cfgs["detection"], cfgs["detection"]["level_1"]["revision"])
    p.parent.mkdir(parents=True, exist_ok=True)
    det.to_parquet(p, index=False)
    return det, key


def with_base_pixels(det: pd.DataFrame, det_key: str, cfgs: dict, manifest: pd.DataFrame) -> pd.DataFrame:
    mode = cfgs["geolocation"]["ground_plane"]["base_pixel"]
    out = det.copy()
    if mode == "bbox_bottom_center":
        out["base_u"], out["base_v"] = out.bbox_base_u, out.bbox_base_v
        return out
    if mode == "sam2_mask_bottom":
        from src.detection.sam2_base import refine_bases
        l2 = cfgs["detection"]["level_2"]
        key = sha256_obj({"det": det_key, "sam": l2["segmenter_model_id"], "rev": l2["segmenter_revision"]})
        p = cache_lookup(f"sam_{key}.parquet")
        if p.exists():
            sam = pd.read_parquet(p)
        else:
            sam = refine_bases(det, manifest, l2["segmenter_model_id"], l2["segmenter_revision"],
                               cfgs["detection"]["device"])
            sam.to_parquet(p, index=False)
        out["base_u"], out["base_v"] = sam.sam_base_u.values, sam.sam_base_v.values
        out["sam_ok"] = sam.sam_ok.values
        return out
    raise ValueError(f"unknown base_pixel {mode}")


def run_stages(cfgs: dict, manifest: pd.DataFrame, manifest_hash: str, panos: pd.DataFrame,
               corridor: str = "montpelier_main"):
    det, dkey = get_detections(cfgs, manifest, manifest_hash)
    det = with_base_pixels(det, dkey, cfgs, manifest)
    if det.empty:
        obs = det.assign(x=[], y=[], method=[], obs_id=[])
    else:
        obs = geolocate(det, manifest, panos, cfgs["geolocation"])
        obs["obs_id"] = obs.det_key
    lum_t = cfgs["detection"]["level_1"]["stage_2_luminaire"]["luminaire_threshold"]
    assets = consolidate(obs, cfgs["geolocation"]["dedup"], lum_t)
    gp = cfgs["geolocation"].get("gmp_prior") or {}
    if gp.get("enabled"):
        from src.priors import gmp, verify
        assets = verify.snap(assets, gmp.load_poles(cfgs["sampling"]["crs"]["metric"], corridor), gp)
    z = cfgs["sampling"].get("zoom") or {}
    if z.get("threshold") is not None and len(assets):
        assets = apply_zoom(assets, cfgs, corridor)
    info = {
        "detection_cache_key": dkey, "pole_detections": len(det),
        "obs_by_method": obs.method.value_counts().to_dict() if len(obs) else {},
        "base_truncated_frac": float(det.base_truncated.mean()) if len(det) else None,
        "assets": len(assets), "assets_lit": int(assets.has_luminaire.sum()) if len(assets) else 0,
    }
    return obs, assets, info


def apply_zoom(assets: pd.DataFrame, cfgs: dict, corridor: str) -> pd.DataFrame:
    """Poles with a zoom image within match_radius_m of its aim point are called lit iff zoom score >= threshold."""
    import numpy as np
    from scipy.spatial import cKDTree
    from src.detection.zoom_score import score_zoom
    from src.sampling.zoom import load_zoom_manifest
    z = cfgs["sampling"]["zoom"]
    zman, zh = load_zoom_manifest(corridor, z.get("aim", "map_position"))
    a = assets.copy()
    a["zoom_image_id"], a["zoom_score"] = -1, np.nan
    if zman is None:
        return a
    sc = score_zoom(zman, zh, cfgs["detection"]).set_index("zoom_image_id")
    zm = zman.join(sc, on="image_id")
    d, i = cKDTree(zm[["target_x", "target_y"]].to_numpy()).query(a[["x", "y"]].to_numpy())
    hit = d <= z["match_radius_m"]
    a.loc[hit, "zoom_image_id"] = zm.image_id.to_numpy()[i[hit]]
    a.loc[hit, "zoom_score"] = zm.zoom_score.to_numpy()[i[hit]]
    a.loc[hit, "has_luminaire"] = a.loc[hit, "zoom_score"] >= z["threshold"]
    return a
