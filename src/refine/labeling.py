"""AI labeling with Codex (OD-015/OD-017): one label per predicted pole, from its images.

Targets: every predicted pole that does not touch an EXAM pole. Poles touching DECIDE poles are labeled
blind and used ONLY to measure Codex-vs-JC agreement (never training). EXAM poles never reach Codex.
Per pole Codex sees up to 3 images: the zoom image aimed at the pole top (if any) and the 2 best sightings
with the pole box drawn. Labels: light / no_light / not_pole / unsure.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

from src.refine.codex_runner import run_codex
from src.utils.io import DATA_PROCESSED, DATA_RAW

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["poles"],
    "properties": {"poles": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["pole", "label", "confidence", "evidence"],
        "properties": {
            "pole": {"type": "string"},
            "label": {"type": "string", "enum": ["light", "no_light", "not_pole", "unsure"]},
            "confidence": {"type": "number"},
            "evidence": {"type": "string"}}}}}}

PROMPT = """You are labeling utility poles for a public streetlight inventory (Vermont, USA).
For each pole ID below you get up to 3 images (file names start with the pole ID):
- `<ID>_zoom.jpg`: a narrow 30° view aimed at where the pole top should be (may be slightly off-target).
- `<ID>_s1.jpg`, `<ID>_s2.jpg`: wider street views; the MAGENTA box marks the pole being labeled.

Label each pole with exactly one of:
- `light`: the marked pole carries at least one street-lighting fixture (cobra-head, LED flat-head on an arm,
  post-top lantern, or a floodlight aimed at the road).
- `no_light`: it is a pole but carries no street light (only wires, crossarms, insulators, transformers
  (grey cans), signs, cameras or other equipment).
- `not_pole`: the magenta box is not a pole (tree trunk, branch, sign post only, building edge, shadow...).
- `unsure`: you cannot decide from these images.

Rules: judge only the pole in the magenta box (or the one centred in the zoom). Transformers are not lights.
A light belonging to a different pole nearby does not count. Prefer `unsure` over guessing.
Look only at the attached images; do not open or search any files.
Pole IDs in this batch: {ids}
Return JSON matching the schema: one entry per pole ID, with a confidence 0-1 and a short evidence note."""


def _crop_with_box(img_path: Path, box, out: Path):
    im = Image.open(img_path).convert("RGB")
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    half = max(1.5 * w, 0.45 * h, 60)
    cx = (x0 + x1) / 2
    c = (max(0, int(cx - half)), max(0, int(y0 - 0.75 * h)), min(im.width, int(cx + half)), min(im.height, int(y1 + 20)))
    ImageDraw.Draw(im).rectangle([x0, y0, x1, y1], outline=(255, 0, 255), width=3)
    im = im.crop(c)
    if max(im.size) < 400:                                  # upscale small crops so details stay visible
        k = 400 / max(im.size)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    im.save(out, quality=92)


def stage(assets: pd.DataFrame, obs: pd.DataFrame, manifest: pd.DataFrame, zman: pd.DataFrame | None,
          out_dir: Path, zoom_radius_m: float = 3.0) -> pd.DataFrame:
    """Write images for each pole; return a map pole_id -> asset_key (kept outside what Codex is asked to read)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = manifest.set_index("image_id").local_path
    ob = obs.set_index("obs_id")
    rows = []
    for n, a in enumerate(assets.itertuples()):
        pid = f"P{n:03d}"
        files = []
        if zman is not None and len(zman):
            d = np.hypot(zman.target_x.to_numpy() - a.x, zman.target_y.to_numpy() - a.y)
            k = int(np.argmin(d))
            if d[k] <= zoom_radius_m:
                f = out_dir / f"{pid}_zoom.jpg"
                Image.open(DATA_RAW / zman.local_path.iloc[k]).convert("RGB").save(f, quality=92)
                files.append(f)
        mem = ob.loc[[m for m in a.member_obs if m in ob.index]]
        if len(mem):
            mem = mem.assign(_r=mem.range_m.fillna(99)).sort_values(["luminaire_score", "pole_score"], ascending=False)
            for j, r in enumerate(mem.head(2).itertuples(), 1):
                f = out_dir / f"{pid}_s{j}.jpg"
                _crop_with_box(DATA_RAW / paths[int(r.image_id)], (r.x0, r.y0, r.x1, r.y1), f)
                files.append(f)
        rows.append({"pole": pid, "asset_key": int(a.asset_key), "files": [str(f) for f in files]})
    return pd.DataFrame(rows)


def label_batches(polemap: pd.DataFrame, stage_dir: Path, record_root: Path, batch: int = 6) -> pd.DataFrame:
    labels = []
    for b in range(0, len(polemap), batch):
        part = polemap.iloc[b:b + batch]
        images = [Path(f) for fs in part.files for f in fs]
        rec_dir = record_root / f"batch_{b // batch:03d}"
        if (rec_dir / "labels.json").exists():                      # resumable
            labels += json.loads((rec_dir / "labels.json").read_text(encoding="utf-8"))
            continue
        rec = run_codex(PROMPT.replace("{ids}", ", ".join(part.pole)), stage_dir, rec_dir, images=images, schema=SCHEMA)
        got = []
        if rec["returncode"] == 0:
            try:
                got = json.loads(rec["last_message"])["poles"]
            except (json.JSONDecodeError, KeyError):
                got = []
        valid = set(part.pole)
        got = [g | {"thread_id": rec["thread_id"], "batch": b // batch, "guard_pass": rec["guard_pass"]}
               for g in got if g.get("pole") in valid]
        (rec_dir / "labels.json").write_text(json.dumps(got, indent=1), encoding="utf-8")
        labels += got
    return pd.DataFrame(labels)
