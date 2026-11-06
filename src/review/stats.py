"""Summarise audit decisions (labels from JC's review; not ground truth)."""
from __future__ import annotations

import collections

from src.review.server import latest_decisions


def summary(run: str | None = None) -> dict:
    dec = latest_decisions(run)
    out = {}
    for (r, _), d in dec.items():
        s = out.setdefault(r, {"reviewed": 0, "decisions": collections.Counter(), "sightings": collections.Counter(),
                               "pred_lit_reviewed": 0, "pred_lit_confirmed": 0, "pred_unlit_reviewed": 0, "pred_unlit_missed_light": 0})
        s["reviewed"] += 1
        s["decisions"][d["decision"]] += 1
        s["sightings"].update(v for v in d["sightings"].values() if v)
        if d["decision"] == "unsure":          # can't-tell is not evidence either way
            continue
        if d["predicted_has_luminaire"]:
            s["pred_lit_reviewed"] += 1
            s["pred_lit_confirmed"] += d["decision"] == "accept"
        else:
            s["pred_unlit_reviewed"] += 1
            s["pred_unlit_missed_light"] += d["decision"] == "has_light"
    for s in out.values():
        s["decisions"], s["sightings"] = dict(s["decisions"]), dict(s["sightings"])
        s["stage2_precision_on_reviewed"] = round(s["pred_lit_confirmed"] / s["pred_lit_reviewed"], 3) if s["pred_lit_reviewed"] else None
    return out
