# 03 — Tonight's Runbook (Session 1)

**Document:** `docs/technical/03_tonight_runbook.md`
**Created:** 2026-11-03
**Goal tonight:** hard blockers cleared, baseline running end to end on the Montpelier corridor, up to 5 iterations logged, a clear read on whether the concept is promising.
**Out of scope tonight:** benchmarks (need GT in other towns), depth model, fine-tuning, TomTom.

Steps marked **[JC]** are done by JC in ArcGIS. Steps marked **[CC]** are done by Claude Code.

**Overnight mode (solo run).** Claude Code runs this on the server alone; JC monitors remotely. Each **STOP** below becomes a logged checkpoint, not a wait, under these pre-approved limits (full rules: CLAUDE.md, Autonomous Server Run):
- Step 2 image download is pre-approved if planned requests ≤ 2,500; above that, ask JC and wait.
- Accept/reject is mechanical by the kill switch; logged `AGENT-DECIDED, pending JC review`.
- No GT hashes registered → stop after Step 3.2 + QA map; no evaluation.
- Anything unclear → ask JC remotely and wait on that item.

---

## Step 0 — Environment [CC]

The server starts empty. Inspect it and install what is missing; log what was installed.

1. `git init` the repo with this package's structure (private GitHub remote from JC). License Apache 2.0. Build the full planned structure: all `src/` modules and all 5 tests in CLAUDE.md.
2. Python 3.11 venv; install `requirements.txt`; install the CUDA build of torch matching the server driver. If `nvidia-smi` fails, ask JC.
3. Log `nvidia-smi`, `torch.cuda.is_available()`, torch/CUDA versions to `experiments/iter_000/env.txt`.
4. Install PostGIS if missing; apply `db/schema.sql` (`FTFLLP_PG_DSN`). Confirm `postgis_full_version()`.
5. Confirm env vars set: `GOOGLE_MAPS_API_KEY`, `FTFLLP_GT_DIR`, `FTFLLP_PG_DSN`. Print only whether each is set, never the value.
6. Write `tests/test_isolation.py` and `tests/test_geometry.py` first (geometry per `01_project_design.md` §3.5: pitch-correct rays, synthetic scene built independently). Both must pass before any pipeline code runs; isolation must pass before Step 4.

## Step 1 — Corridor and ground truth [JC]

1. Draw the corridor in ArcGIS: Berlin Street to US-2 / River Street, ~3 mi. Single polyline in travel order. Export GeoJSON, EPSG:4326 → `data/raw/corridors/montpelier_main.geojson`.
2. Pick 3–4 streetlights you have verified as **DEV**, preferably at different distances from the road and at least one on a slope.
3. Mark every streetlight on the rest of the corridor as **VAL** (`has_luminaire = true`), and every non-lit pole as `has_luminaire = false` (OD-002). Tag each point's `source` (`aerial` / `field` / `posted_reference` / `utility_record` / `gsv_visual`, OD-008). No open streetlight data exists for Montpelier; a request to Public Works or Green Mountain Power can add `utility_record` points later.
4. Export to `$FTFLLP_GT_DIR/montpelier_dev.geojson` and `$FTFLLP_GT_DIR/montpelier_val.geojson`.
5. Give Claude Code the SHA256 of each file (or let it hash them without opening them: `sha256sum` only).

**STOP** — CC confirms hashes are registered and isolation test passes. If GT is not ready, continue Steps 2–3 without evaluation (overnight mode).

## Step 2 — iter_000: imagery manifest [CC]

1. Reproject corridor to EPSG:32145; interpolate points every 10 m.
2. Metadata request per point (`source=outdoor`, `radius=15`). Log status counts (OK / ZERO_RESULTS).
3. Dedupe by `pano_id`. Compute road bearing at each pano.
4. Print: sample points, unique panos, planned image requests, estimated cost against the 10,000/month free cap.
   **STOP** — pre-approved if ≤ 2,500 requests; otherwise ask JC and wait.
5. Download images (4 road-relative headings, FOV 90, pitch +10, 640×640). Cache by key. Retry with backoff; never re-request a cached key.
6. Write `data/raw/images/manifest.parquet`; hash it; register.
7. Sanity check: open 10 random images and confirm heading framing looks right (roadside, poles near center). Record in `experiments/iter_000/notes.md`.
8. Log capture date distribution. Flag if most imagery predates likely LED conversions; JC decides whether that matters for GT.

Decision recorded: manifest accepted / redo.

## Step 3 — iter_001: baseline [CC]

Config: Level 1 (OWLv2 two-stage), default thresholds, single-view ground-plane range with camera height 2.5 m, DBSCAN eps 5 m, min_samples 1.

1. Run Stage 1 + Stage 2 on all images. Store detections in PostGIS.
2. Geolocate, dedupe, write assets.
3. Run `pytest tests/test_isolation.py`.
4. Evaluate on DEV (point-level review allowed) and VAL (aggregate + FP review; recall with and without `gsv_visual` points). Write the FN review pack for JC; do not open it.
5. Write `experiments/iter_001/` per CLAUDE.md. Registry row. Iteration log entry.
6. Produce a QA map (HTML, gitignored, in `data/processed/qa/iter_001.html`) with predicted assets and their best image thumbnails, **without GT points**, so JC can visually check predictions independently.

**STOP** (logged checkpoint) — baseline accepted as reference (exempt from the 0.50 floor, OD-009). JC reviews metrics, QA map and FN pack on audit.

## Step 4 — iter_002 … iter_005: one change each [CC + JC]

Overnight, run the table below in order. The agent does not reorder it; JC's FN review on audit may reorder later iterations.

| Iter | Single change | Targets |
|---|---|---|
| 002 | Geolocation: multi-view triangulation (fallback to ground-plane) | `mislocated`, localization error |
| 003 | Luminaire threshold sweep → choose max VAL recall subject to precision floor | `missed_luminaire`, precision |
| 004 | Pole base pixel from SAM 2 mask instead of bbox bottom | single-view range error |
| 005 | Dedup eps (sweep 3/5/8 m, choose by VAL F1) | `fp_duplicate`, merged neighbors |

Rules:
- One change per iteration. A sweep of one parameter counts as one iteration; the chosen value is logged with the full sweep table.
- Accept only if the kill switch rule is met (≥ 3 pp recall or ≥ 1 m median error improvement for localization changes) and no constraint breaks.
- Rejected iterations are reverted in config and logged.

**STOP** (logged checkpoint) after each iteration: decision logged `AGENT-DECIDED, pending JC review`, commit, push, continue. Hard stops in CLAUDE.md still end the run.

## Step 5 — Close the session [CC]

1. Write `docs/technical/04_phase1_session1_summary.md`: what ran, best accepted iteration, metrics table across iterations, FN cause breakdown, cost used, what is blocking benchmarks, recommended next change.
2. Freeze the best config as `config/frozen/phase1_candidate.yaml` (for benchmarks later; not to be touched).
3. Update `open_decisions.md` with anything new.
4. Commit and push to the private GitHub repo.

## Next session (not tonight)

- [JC] GT for B1, B2, B3 (OD-001).
- [CC] Run frozen config on benchmarks once each; audit log only.
- [JC] Visual go/no-go.
- If positive: depth-model iteration in Montpelier; then GIS audit loop with the engineer.
