# iter_001 — baseline: Level 1 OWLv2 two-stage, ground-plane range h=2.5 m, DBSCAN eps 5 m

**Date:** 2026-11-04
**Level:** 1
**Change:** baseline: Level 1 OWLv2 two-stage, ground-plane range h=2.5 m, DBSCAN eps 5 m
**Hypothesis:** Reference. Zero-shot OWLv2 finds most poles; ground-plane range gives a first localization read.

## Result

**NOT EVALUATED** — ground truth hashes not registered (overnight rule: stop after detection + geolocation + QA map).

## Run

```
{
  "detection_cache_key": "eda379953c87a401",
  "pole_detections": 5857,
  "obs_by_method": {
    "none": 4487,
    "ground_plane": 1370
  },
  "base_truncated_frac": 0.0,
  "assets": 328,
  "assets_lit": 118,
  "images_used": 1092,
  "api_calls_this_run": 0,
  "api_calls_cumulative_month": 1092,
  "runtime_s": 8.0,
  "gpu": "NVIDIA GeForce RTX 3090",
  "gt_registered": {
    "DEV": false,
    "VAL": false
  },
  "qa_map": ".\\data\\processed\\qa\\iter_001.html",
  "postgis": "written"
}
```
