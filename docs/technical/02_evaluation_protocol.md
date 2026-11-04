# 02 — Evaluation Protocol

**Document:** `docs/technical/02_evaluation_protocol.md`
**Version:** 1.0 — LOCKED for Phase 1
**Created:** 2026-11-03

## 1. Ground truth

- Created by JC in ArcGIS from mixed sources (OD-008). Exported to `$FTFLLP_GT_DIR` (outside the repo) as GeoJSON or CSV with: `gt_id`, `lat`, `lon`, `has_luminaire` (non-lit poles included, OD-002), `split` (DEV / VAL / B1 / B2 / B3), `verified_date`, `source` (`aerial` / `field` / `posted_reference` / `utility_record` / `gsv_visual`), optional `notes`.
- Every evaluation reports VAL luminaire recall twice: all points, and excluding `source = gsv_visual` (circular with the pipeline's imagery). Decisions use all points; the gap is reported.
- One file per split is preferred, so a run can load only the split it is allowed to see.
- Hash registered in `data/raw/file_hashes.json` before use. Hash re-checked at every evaluation.
- Coverage: GT must cover the full corridor within `evaluation.corridor_buffer_m` of the centerline. Anything outside the buffer is excluded from both GT and predictions before matching.

## 2. Matching

1. Restrict predictions and GT to the split's corridor buffer.
2. For VAL, remove anything within `match_radius_m` of a DEV point.
3. Build the distance matrix in EPSG:32145.
4. One-to-one Hungarian assignment (`scipy.optimize.linear_sum_assignment`); pairs farther than `match_radius_m` are unmatched.
5. Luminaire stage: match predicted assets with `has_luminaire = true` against GT with `has_luminaire = true`.
6. Pole stage (only if OD-002 resolves to "GT includes non-lit poles"): match all predicted poles against all GT poles.

## 3. Metrics

| Metric | Definition |
|---|---|
| recall | TP / GT positives |
| precision | TP / predicted positives |
| F1 | harmonic mean |
| loc_median_m, loc_p90_m, loc_max_m | over matched pairs |
| fn_detected_not_lit | GT luminaires matched to a predicted pole with has_luminaire = false |
| fn_mislocated | GT luminaires with a predicted luminaire between match_radius and 2× match_radius |
| fp_duplicate | predicted luminaires within 2× eps of a TP (dedup failure) |

Always report luminaire and localization metrics together. A high recall with bad localization is not a pass.

## 4. Sensitivity check (report, do not tune)

Report recall at match radii 3, 5, 10, 15 m. This shows how much of the result depends on the chosen radius. The decision radius stays `match_radius_m`.

## 5. False negative review (every FN, individually)

Done by **JC**, not by Claude Code: reviewing an FN means looking at imagery at the GT point, which would give the agent point-level knowledge of VAL. `src/evaluation/` writes an FN review pack to `data/processed/fn_review/iter_NNN/` (gitignored): one entry per FN `gt_id` with nearest pano ID, distance, capture date, and image crops aimed at the point. No coordinates in the pack. The agent does not open the pack; the FN table in `notes.md` stays `pending JC` until JC fills it.

For each FN `gt_id`, record one cause:
- `no_imagery` — no pano within range
- `date_mismatch` — pano capture date earlier than install / later than removal (check with JC)
- `occluded` — tree, truck, building
- `too_far` — nearest pano > 25 m
- `missed_pole` — pole visible but not detected
- `missed_luminaire` — pole detected, fixture missed
- `mislocated` — detected, but outside the match radius
- `other` — describe

## 6. False positive review (aggregate)

Count FPs by category: non-lit utility pole, sign/signal, tree/branch, building or private light, duplicate, other. Note geographic clusters.

## 7. Benchmarks

- Run once per phase, after VAL decisions are final.
- Same frozen config as the final accepted VAL iteration. No changes between areas.
- Appended to `experiments/benchmark_audit.jsonl` with `audit_only: true`.

## 8. What counts as leakage

- Any pipeline code path that reads GT
- Choosing parameters by looking at individual VAL or benchmark GT points (DEV is allowed)
- Downloading or viewing benchmark imagery before the benchmark run
- Re-running a benchmark after seeing its result and changing anything
- Using GT to filter, weight, or seed detections

Any of these is logged in `protocol_deviations.md` and invalidates the affected results.
