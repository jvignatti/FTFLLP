"""Pole base pixel from a SAM 2 mask prompted by the pole bbox (iter_004 change).

Base = lowest mask row; u = median column of mask pixels in the bottom 3 rows.
Falls back to bbox bottom centre when the mask is empty.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from PIL import Image
from tqdm import tqdm

from src.utils.io import DATA_RAW


class SAM2Base:
    def __init__(self, model_id: str, revision: str, device: str):
        from transformers import Sam2Model, Sam2Processor
        self.device = device
        self.processor = Sam2Processor.from_pretrained(model_id, revision=revision)
        self.model = Sam2Model.from_pretrained(model_id, revision=revision).to(device).eval()

    @torch.inference_mode()
    def bases(self, image: Image.Image, boxes: list[list[float]]) -> list[tuple[float, float, bool]]:
        if not boxes:
            return []
        inputs = self.processor(images=image, input_boxes=[boxes], return_tensors="pt").to(self.device)
        out = self.model(**inputs, multimask_output=False)
        masks = self.processor.post_process_masks(out.pred_masks.cpu(), inputs["original_sizes"].cpu())[0]
        res = []
        for b, m in zip(boxes, masks):
            m = m[0].numpy() > 0 if m.ndim == 3 else m.numpy() > 0
            rows = np.flatnonzero(m.any(1))
            if len(rows) == 0:
                res.append(((b[0] + b[2]) / 2, b[3], False))
                continue
            vb = rows.max()
            cols = np.flatnonzero(m[max(0, vb - 2):vb + 1].any(0))
            res.append((float(np.median(cols)), float(vb + 1), True))
        return res


def refine_bases(dets: pd.DataFrame, manifest: pd.DataFrame, model_id: str, revision: str, device: str) -> pd.DataFrame:
    sam = SAM2Base(model_id, revision, device)
    paths = manifest.set_index("image_id").local_path
    out = dets.copy()
    out["sam_base_u"], out["sam_base_v"], out["sam_ok"] = out.bbox_base_u, out.bbox_base_v, False
    for iid, g in tqdm(out.groupby("image_id"), desc="sam2"):
        im = Image.open(DATA_RAW / paths[iid]).convert("RGB")
        res = sam.bases(im, g[["x0", "y0", "x1", "y1"]].values.tolist())
        out.loc[g.index, "sam_base_u"] = [r[0] for r in res]
        out.loc[g.index, "sam_base_v"] = [r[1] for r in res]
        out.loc[g.index, "sam_ok"] = [r[2] for r in res]
    return out
