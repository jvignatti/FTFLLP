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

## Run history

- **Attempt 1 (failed, nothing recorded):** detection completed (cached), then the PostGIS write failed with `detections_image_id_fkey`: panoramas/images had never been inserted (`write_panos_images` was not called). Fixed in 7f80c2c, which writes them idempotently before iteration rows. No config or detection change.
- **Attempt 2 (this record):** reused the cached detections (same cache key), 0 API calls.

## Observations (agent, not a decision)

- 5,857 pole detections on 983 of 1,092 images (5.4 per image). Query mix: utility pole 3,646, street light pole 1,896, lamp post 315.
- **77% of detections get no location** (4,487). Most have the base within 2° of the horizon (3,096) or a ground-plane range > 30 m (1,391): distant poles seen far down the road in the diagonal views. They are discarded by `min_depression_deg` / `max_range_m` as configured. With a pano every ~10 m, most poles also get a near view. Located ranges: p10 9.2 m, median 17.9 m, p90 26.9 m.
- Some high-score detections (308 with pole_score > 0.5) fall in the "near horizon" group. A base hidden by cars or vegetation would push the bbox bottom up and look like a far pole. Check in the QA map / FN review.
- 328 assets after DBSCAN (eps 5 m), 118 with has_luminaire at threshold 0.15. Over 2.8 km that is about 1 asset per 8.5 m. That is dense for poles; expect duplicates (OD-012 nested boxes) and FPs. Scoring needs GT.
- Luminaire score per detection: median 0.08, p90 0.16, p99 0.36; 675 detections ≥ 0.15.
- Pole box width: p10 8 px, median 18 px, p90 52 px. This matches JC's OD-011 concern (narrow shaft boxes → 1.6× width crops of ~13–30 px).
