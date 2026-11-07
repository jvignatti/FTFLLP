"""Level 1: OWLv2 zero-shot, two-stage (poles, then luminaire on the upper pole crop)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from PIL import Image
from torchvision.ops import nms
from tqdm import tqdm

from src.utils.io import DATA_RAW


STAGE2_CHUNK = 4   # crops per Stage-2 forward pass; each crop is processed independently, so results don't depend on it


def resolve_revision(model_id: str, revision: str | None) -> str:
    """Return a commit SHA. 'pin at first run…' or empty -> resolve current main."""
    if revision and len(revision) == 40 and all(c in "0123456789abcdef" for c in revision):
        return revision
    from huggingface_hub import model_info
    return model_info(model_id).sha


def set_determinism(seed: int):
    import random
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


class OWLv2:
    def __init__(self, model_id: str, revision: str, device: str, *, local_files_only: bool = False):
        from transformers import Owlv2ForObjectDetection, Owlv2Processor
        self.device = device
        self.processor = Owlv2Processor.from_pretrained(model_id, revision=revision, local_files_only=local_files_only)
        self.model = Owlv2ForObjectDetection.from_pretrained(model_id, revision=revision, local_files_only=local_files_only).to(device).eval()

    @torch.inference_mode()
    def raw(self, images: list[Image.Image], queries: list[str]):
        """Return per image: (boxes_xyxy_px [N,4], scores [N,Q]) in that image's pixel frame."""
        inputs = self.processor(text=[queries] * len(images), images=images, return_tensors="pt").to(self.device)
        out = self.model(**inputs)
        probs = torch.sigmoid(out.logits).float().cpu()           # B, N, Q
        boxes = out.pred_boxes.float().cpu()                       # B, N, 4 (cx,cy,w,h) on padded square
        res = []
        for b, im in enumerate(images):
            s = float(max(im.size))                                # OWLv2 pads bottom/right to square
            cx, cy, w, h = boxes[b].unbind(-1)
            xyxy = torch.stack([(cx - w / 2) * s, (cy - h / 2) * s, (cx + w / 2) * s, (cy + h / 2) * s], -1)
            res.append((xyxy, probs[b]))
        return res


def detect_poles(model: OWLv2, images: list[Image.Image], cfg: dict) -> list[list[dict]]:
    c = cfg["level_1"]["stage_1_pole"]
    out = []
    for (xyxy, probs), im in zip(model.raw(images, c["queries"]), images):
        score, q = probs.max(-1)
        keep = score >= c["score_threshold"]
        xyxy, score, q = xyxy[keep], score[keep], q[keep]
        if len(score):
            k = nms(xyxy, score, c["nms_iou"])
            xyxy, score, q = xyxy[k], score[k], q[k]
        W, H = im.size
        dets = []
        for bb, s, qi in zip(xyxy.tolist(), score.tolist(), q.tolist()):
            x0, y0, x1, y1 = max(0, bb[0]), max(0, bb[1]), min(W, bb[2]), min(H, bb[3])
            if y1 - y0 < c["min_bbox_height_px"]:
                continue
            if c.get("max_width_to_height") and (x1 - x0) > c["max_width_to_height"] * (y1 - y0):
                continue
            dets.append({"bbox": [x0, y0, x1, y1], "score": s, "query": c["queries"][qi],
                         "base_truncated": y1 >= H - 1})
        out.append(dets)
    return out


def luminaire_crop(bbox, W: int, H: int, crop_cfg: dict):
    """Upper part of the pole bbox, centred, width per crop_cfg (OD-011)."""
    x0, y0, x1, y1 = bbox
    w, h = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    k, _, basis = crop_cfg["width_rule"].partition("x_bbox_")
    if basis not in ("width", "height"):
        raise ValueError(f"bad crop width_rule {crop_cfg['width_rule']!r}")
    cw = float(k) * (w if basis == "width" else h)
    hw = max(cw, w) / 2
    up = (crop_cfg.get("extend_above_frac") or 0) * h
    return (max(0, int(cx - hw)), max(0, int(y0 - up)), min(W, int(np.ceil(cx + hw))),
            min(H, int(np.ceil(y0 + crop_cfg["top_frac"] * h))))


def classify_luminaires(model: OWLv2, image: Image.Image, poles: list[dict], cfg: dict) -> list[dict]:
    c = cfg["level_1"]["stage_2_luminaire"]
    if not poles:
        return []
    W, H = image.size
    crops, boxes = [], []
    for p in poles:
        cb = luminaire_crop(p["bbox"], W, H, c["crop"])
        if cb[2] - cb[0] < 2 or cb[3] - cb[1] < 2:
            cb = (int(p["bbox"][0]), int(p["bbox"][1]), int(np.ceil(p["bbox"][2])), int(np.ceil(p["bbox"][3])))
        crops.append(image.crop(cb))
        boxes.append(cb)
    lum_q, dis_q = list(c["queries"]), list(c.get("distractor_queries") or [])
    res = []
    raw = []
    for i in range(0, len(crops), STAGE2_CHUNK):   # memory: ~0.65 GB host RAM per crop in one processor call
        raw += model.raw(crops[i:i + STAGE2_CHUNK], lum_q + dis_q)
    for (xyxy, probs), cb in zip(raw, boxes):
        lum = probs[:, :len(lum_q)]
        flat = lum.max(-1).values
        if dis_q:   # a box only counts if a luminaire query beats every distractor on that box
            flat = torch.where(flat > probs[:, len(lum_q):].max(-1).values, flat, torch.zeros_like(flat))
        n = int(flat.argmax())
        q = int(lum[n].argmax())
        bb = xyxy[n].tolist()
        res.append({"score": float(flat[n]), "query": lum_q[q],
                    "bbox": [bb[0] + cb[0], bb[1] + cb[1], bb[2] + cb[0], bb[3] + cb[1]], "crop": list(cb)})
    return res


def run_detection(manifest: pd.DataFrame, cfg: dict, revision: str, batch_size: int = 8) -> pd.DataFrame:
    """One row per pole detection with its luminaire score. Base pixel = bbox bottom centre."""
    set_determinism(cfg["random_seed"])
    device = cfg["device"] if torch.cuda.is_available() or cfg["device"] == "cpu" else "cpu"
    model = OWLv2(cfg["level_1"]["model_id"], revision, device)
    rows = []
    ids = manifest.image_id.tolist()
    paths = [DATA_RAW / p for p in manifest.local_path]
    for i in tqdm(range(0, len(ids), batch_size), desc="detect"):
        ims = [Image.open(p).convert("RGB") for p in paths[i:i + batch_size]]
        for iid, im, poles in zip(ids[i:i + batch_size], ims, detect_poles(model, ims, cfg)):
            lums = classify_luminaires(model, im, poles, cfg)
            for k, (p, lum) in enumerate(zip(poles, lums)):
                x0, y0, x1, y1 = p["bbox"]
                rows.append({
                    "det_key": f"{iid}_{k}", "image_id": iid, "pole_score": p["score"], "pole_query": p["query"],
                    "x0": x0, "y0": y0, "x1": x1, "y1": y1, "base_truncated": p["base_truncated"],
                    "bbox_base_u": (x0 + x1) / 2, "bbox_base_v": y1,
                    "luminaire_score": lum["score"], "luminaire_query": lum["query"],
                    "lum_x0": lum["bbox"][0], "lum_y0": lum["bbox"][1], "lum_x1": lum["bbox"][2], "lum_y1": lum["bbox"][3],
                })
    del model                          # release the model: chains/sweeps call this many times per process
    import gc
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return pd.DataFrame(rows)
