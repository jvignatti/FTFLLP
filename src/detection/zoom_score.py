"""Stage 2 on pole-top zoom images: OWLv2 with the configured luminaire + distractor queries over the whole
zoom frame (FOV 30°, pole centred). Score = best luminaire box that beats every distractor on that box.
Cached by (zoom manifest hash, model revision, queries)."""
from __future__ import annotations

import pandas as pd
import torch
from PIL import Image
from tqdm import tqdm

from src.detection.owlv2 import OWLv2, set_determinism
from src.utils.hashing import sha256_obj
from src.utils.io import DATA_PROCESSED, DATA_RAW, cache_lookup

CACHE = DATA_PROCESSED / "cache"


def score_zoom(zman: pd.DataFrame, zhash: str, det_cfg: dict, batch: int = 4) -> pd.DataFrame:
    l1 = det_cfg["level_1"]
    s2 = l1["stage_2_luminaire"]
    lum_q, dis_q = list(s2["queries"]), list(s2.get("distractor_queries") or [])
    # Apache-2.0: use the larger fixture scorer without changing Stage-1 pole detection.
    model_id = "google/owlv2-large-patch14-ensemble"
    revision = "95e26936e865f87db1742128404b3c035d47d89d"
    key = sha256_obj({"zoom": zhash, "model": model_id, "rev": revision, "lum": lum_q, "dis": dis_q, "seed": det_cfg["random_seed"]})
    p = cache_lookup(f"zoom_{key}.parquet")
    if p.exists():
        return pd.read_parquet(p)
    set_determinism(det_cfg["random_seed"])
    m = OWLv2(model_id, revision, det_cfg["device"] if torch.cuda.is_available() else "cpu",
              local_files_only=True)
    rows = []
    ids, paths = zman.image_id.tolist(), [DATA_RAW / x for x in zman.local_path]
    for i in tqdm(range(0, len(ids), batch), desc="zoom"):
        ims = [Image.open(x).convert("RGB") for x in paths[i:i + batch]]
        for iid, (xyxy, probs) in zip(ids[i:i + batch], m.raw(ims, lum_q + dis_q)):
            lum = probs[:, :len(lum_q)]
            best = lum.max(-1).values
            if dis_q:
                best = torch.where(best > probs[:, len(lum_q):].max(-1).values, best, torch.zeros_like(best))
            n = int(best.argmax())
            b = xyxy[n].tolist()
            rows.append({"zoom_image_id": int(iid), "zoom_score": float(best[n]), "zoom_query": lum_q[int(lum[n].argmax())],
                         "zx0": b[0], "zy0": b[1], "zx1": b[2], "zy1": b[3]})
    del m
    import gc
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    out = pd.DataFrame(rows)
    p.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(p, index=False)
    return out
