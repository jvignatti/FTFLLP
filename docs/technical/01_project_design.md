# 01 — Project Design

**Document:** `docs/technical/01_project_design.md`
**Version:** 1.0
**Created:** 2026-11-03

## 1. Problem

Vermont has no statewide inventory of public lighting. Building one by field survey is slow and expensive. This project tests whether an inventory can be generated from existing street-level imagery and then audited by GIS engineers, so engineering time goes to verification instead of collection.

## 2. Hypothesis

From GSV imagery along a corridor, an open-source zero-shot detector plus camera geometry can place streetlight poles within 5 m of their true position, finding at least 80% of them, with at least 70% of predictions being real streetlights.

## 3. Pipeline stages

### 3.1 Sampling

- Input: corridor polyline from JC (EPSG:4326), reprojected to EPSG:32145 (NAD83 / Vermont State Plane, meters) for all distance math.
- Interpolate points every `sampling.interval_m` (default 10 m).
- For each point, call the **Street View metadata endpoint** (free, unlimited, no image quota). It returns `pano_id`, pano `location`, and capture `date`. It does **not** return the car's heading.
- Deduplicate by `pano_id`. Several sample points often snap to the same panorama; dedup before image requests is where most of the cost saving comes from.
- Use `source=outdoor` to avoid indoor/business panoramas.
- Store pano capture date; flag panos older than `sampling.max_capture_age_years` for review (not excluded).

### 3.2 Image requests (recommended sampling — "most efficient path")

- **Road-relative headings, not cardinal.** Compute road bearing at each pano from the corridor geometry. Request headings at bearing + {45°, 135°, 225°, 315°}. Each view looks diagonally at one roadside, so poles fall near image center instead of being split across the edges of a north/east/south/west frame.
- **FOV 90°, size 640×640** (Static API max). FOV 120° would cut requests in half but costs pixel density. A ~0.6 m fixture at 25 m is about 8 px wide at FOV 90° and about 4 px at FOV 120°, which is too small for zero-shot detection. Keep 90°.
- **Pitch +10°.** Luminaires sit roughly 7–10 m high; pole bases are below the camera. With a square 90° frame, pitch +10° covers about −35° to +55°, enough for both base and fixture within ~25 m.
- Each of heading/FOV/pitch is a single iteration variable if changed later.
- Cache key: `(pano_id, heading, pitch, fov, size)`. Never request the same key twice.

### 3.3 Cost model (verified 2026-11-03)

- Metadata: no charge.
- Static Street View: 10,000 free billable events per month, then $7.00 per 1,000 (first tier).
- Montpelier corridor, ~3 mi ≈ 4.8 km. At ~1 pano per 10 m → ~480 panos × 4 headings ≈ 1,900 images.
- 3 benchmark areas at a similar length ≈ 5,800 more.
- Phase 1 total ≈ 7,700 images, within the monthly free cap if nothing is re-requested. `sampling.max_image_requests` is a hard stop.

### 3.4 Detection (two-stage)

- **Stage 1 — poles.** Zero-shot open-vocabulary detector with text queries from `config/detection.yaml` ("utility pole", "street light pole", "lamp post"). Output: bbox, score, query.
- **Stage 2 — luminaire.** Crop the upper portion of each pole bbox plus margin (the arm can extend sideways). Run the detector with luminaire queries ("street light", "street lamp fixture", "cobra head light"). `has_luminaire = max_score ≥ detection.luminaire_threshold`.
- Pole-first matches JC's design: the pole database is a by-product and is useful even where luminaire classification is wrong.

### 3.5 Geolocation

Camera model per image (pinhole, no roll, pitch applied as a rotation):
- `f = (W/2) / tan(FOV/2)` pixels
- For pixel (u, v), camera-frame ray: `x = u − W/2` (right), `y = H/2 − v` (up), `z = f` (forward)
- Rotate by pitch θ: `up = y·cosθ + z·sinθ`, `fwd = z·cosθ − y·sinθ`, `right = x`
- azimuth = `heading + atan2(right, fwd)`; elevation = `atan2(up, hypot(right, fwd))`
- Do **not** use the shortcut `elevation = pitch + atan((H/2 − v)/f)`. It is only exact on the center column; at pitch +10° and FOV 90° it is off by degrees near the edges, and 1° of elevation error at 30 m range is about ±6 m.
- `tests/test_geometry.py` must build its synthetic scene with an independent method (project a known 3D world point into the image), not with this same formula, so a shared error cannot pass.

**Baseline — single-view ground-plane range.** Use the pole base pixel (bottom-center of the pole bbox in Level 1; SAM 2 mask bottom in Level 2). With camera height `h` (config, default 2.5 m, calibrated on DEV):
- `range = h / tan(−elevation_base)`, valid only if elevation_base < −2° (otherwise discard; too far or above horizon)
- Point = pano location + range along azimuth (in EPSG:32145)
- Assumes flat ground between camera and pole. Fails on slopes and curbs; that is exactly what the triangulation iteration should fix.

**Iteration — multi-view triangulation.** Group observations from panos within `geolocation.triangulation_max_baseline_m` whose rays intersect within `geolocation.ray_gap_m`. Solve the least-squares intersection of ≥ 2 bearing rays. Reject intersections with ray angle < `geolocation.min_ray_angle_deg` (near-parallel rays give unstable points). Fall back to ground-plane range if only one view.

**Phase 2 — monocular depth.** Metric depth model sampled at the pole base. Montpelier only, after benchmarks are positive. License check required (some sizes of popular depth models are non-commercial).

### 3.6 Deduplication

- DBSCAN on geolocated observations in EPSG:32145, `eps = dedup.eps_m` (default 5 m), `min_samples = dedup.min_samples` (default 1 for the baseline, so single-view poles still count).
- Asset location: score-weighted mean of member points (triangulated points weighted above single-view).
- Asset `has_luminaire`: true if any member observation has luminaire score ≥ threshold (recall-first). `luminaire_score` = max.
- Asset keeps: n_observations, n_panos, capture date range, best image reference.

### 3.7 Storage

PostGIS, schema in `db/schema.sql`. Geometry stored in EPSG:4326 with a generated EPSG:32145 column for distance queries.

### 3.8 Enrichment (after evaluation)

- **Primary:** VTrans LRS route and milepoint via nearest-segment snap (reuse the centerline approach from FTFLFD's `pull_road_centerline.py`). Store route ID, measure, side (left/right of travel direction), offset distance.
- **Optional:** TomTom map-matching / reverse geocode for segment ID and attributes, behind a flag.
- Enrichment never moves the asset point used for evaluation.

## 4. Why these choices

| Choice | Reason |
|---|---|
| GSV for POC | JC's decision: widest coverage, hardest path, proves the method; teams with ARAN or Mapillary access can swap the imagery source |
| Zero-shot first | No labeled data exists tonight; boring models first |
| Pole-first | Poles are large and easy; luminaires are small. Separating them shows which stage fails |
| Road-relative diagonal headings | Same cost as cardinal, better framing |
| Pano dedup via free metadata | Largest cost saving, zero accuracy cost |
| Geographic splits | Assets are spatial; random splits would leak neighbors |
| Recall-first | A missed light costs a field search; a false positive costs a click |

## 5. Phase 2 and beyond (reference only, do not implement)

- Depth-based geolocation (Montpelier first)
- Fine-tuning on GIS audit labels
- Imagery source swap (ARAN, Mapillary, state ortho/oblique)
- Night-time or "working light" layer from other data
- Statewide run planning (cost, tiling, scheduling)
