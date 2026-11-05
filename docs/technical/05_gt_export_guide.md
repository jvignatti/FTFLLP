# 05 — Ground-Truth Export Guide (for JC)

**Document:** `docs/technical/05_gt_export_guide.md`
**Created:** 2026-11-04
**Spec:** `02_evaluation_protocol.md` §1. This guide is only the checklist; the protocol wins on any conflict.

Claude Code never opens these files. It only hashes them (`python -m src.cli register-gt`), and `src/evaluation/` reads them at scoring time.

## 1. Extent

- The corridor is **Berlin St + River St only** (PD-001), 2.8 km, from the Berlin St end to the River St end. Barre St is not in scope.
- Cover everything within **30 m** of the centreline (`evaluation.corridor_buffer_m`), on both sides. Points beyond 30 m are dropped from both GT and predictions anyway.
- Missing a light inside the buffer turns a correct detection into a false positive, so completeness matters more than speed.

## 2. What to mark

| Mark | `has_luminaire` |
|---|---|
| Every pole carrying at least one street-lighting fixture (cobra-head, LED flat-head, post-top lantern, road-facing floodlight) | `true` |
| Every other pole in or along the right-of-way: wooden utility poles without a light, signal poles without a luminaire arm, etc. (OD-002) | `false` |

One point per **pole**, at the **pole base**, not at the fixture. Wall/building lights and lights on private property set back from the road are out of scope.

## 3. Fields (one attribute table, both files)

| Field | Type | Values |
|---|---|---|
| `gt_id` | text | unique and stable, e.g. `MP-0001`; never reused |
| `has_luminaire` | boolean (or `true`/`false` text) | see §2 |
| `split` | text | `DEV` or `VAL` |
| `source` | text | `aerial`, `field`, `posted_reference`, `utility_record`, `gsv_visual` |
| `verified_date` | date | when you confirmed the point |
| `luminaire_count` | integer | optional; default 1 (OD-004) |
| `notes` | text | optional |

- `source` matters: points confirmed only from Street View (`gsv_visual`) are reported separately (OD-008).
- **Do not copy GMP poles into GT** (OD-010, decided 2026-11-04). GMP is now a pipeline input (the verifier), so GT built from GMP would score the pipeline against its own input. Place each GT point from the **VCGI orthophoto** (`aerial`; OrthoFinder / opendata imagery, or the QA map's VCGI layer), from the field, or from Street View (`gsv_visual`). Seeing GMP while you work is fine; copying its coordinates is not.
- `utility_record` is reserved for a utility list that is **not** GMP's open layer (e.g. a Public Works or GMP streetlight billing list).
- The 2019-07 imagery stretch (250–450 m from the Berlin St end) may predate changes; note anything you know changed there.

## 4. DEV vs VAL

- **DEV:** 3–4 streetlights you have verified yourself, ideally at different distances from the road and at least one on a slope. Used for calibration (camera height) and may be inspected point by point.
- **VAL:** everything else on the corridor. Only aggregate metrics are used for decisions.
- Keep DEV points at least 10 m (`match_radius_m`) from VAL points where you can; VAL points within 10 m of a DEV point are excluded from VAL metrics automatically.

## 5. Export

1. ArcGIS Pro: *Features To JSON*, with **Output to GeoJSON** and **Project to WGS_1984** checked (EPSG:4326, point geometry).
2. Two files, exact names:
   - `montpelier_dev.geojson` (split = DEV)
   - `montpelier_val.geojson` (split = VAL)
3. Save them to a folder **outside the repo**, e.g. `D:\Personal\FTFLLP_GT\`.
4. Point the pipeline at it, in either place:
   - `.env`: `FTFLLP_GT_DIR=D:/Personal/FTFLLP_GT`
   - or a user env var: `setx FTFLLP_GT_DIR "D:\Personal\FTFLLP_GT"`
5. Tell CC "GT ready". CC runs `register-gt` (SHA256 only), the isolation test, and re-runs iter_001 with scoring.

After registration, editing a GT file changes its hash and evaluation refuses to run. That is intended: a GT change is a logged protocol event, not a silent fix.
