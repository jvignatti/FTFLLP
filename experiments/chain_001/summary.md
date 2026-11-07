# chain_001 — provisional overnight chain

One change per step, built on the last accepted step. Decided mechanically on **proxy** metrics fixed in `config/overnight_chain.yaml` before the run. **Not official iterations:** they re-run with ground truth and the CLAUDE.md kill switch when GT exists. Decisions: AGENT-DECIDED, pending JC review.

Labels: {'no_light': 44, 'light': 28, 'not_pole': 25} reviewed poles from `explore_001/C5_gmp_verifier` (AUDIT set, OD-014 b assumed).

| Step | Change | Decision | Light precision | Light recall (of JC-accepted) | Proxy F1 | Lit | Assets | GMP coverage | GMP median m | Assets / GMP pole |
|---|---|---|---|---|---|---|---|---|---|---|
| S0_baseline | `iter_001 config` | baseline | 0.301 | 1.0 (28/28) | 0.463 | 118 | 328 | 0.838 | 4.04 | 3.31 |
| S1_distractors | `detection.level_1.stage_2_luminaire.distractor_queries = ['utility pole crossarm', 'electrical transformer', 'power line insulator', 'top of a wooden utility pole']` | **ACCEPT** | 0.368 | 0.929 (26/28) | 0.528 | 89 | 328 | 0.838 | 4.04 | 3.31 |
| S2_crop_height | `detection.level_1.stage_2_luminaire.crop.width_rule = 0.6x_bbox_height` | **ACCEPT** | 0.408 | 0.964 (27/28) | 0.574 | 100 | 328 | 0.838 | 4.04 | 3.31 |
| S3_crop_above | `detection.level_1.stage_2_luminaire.crop.extend_above_frac = 0.75` | **ACCEPT** | 0.518 | 0.964 (27/28) | 0.674 | 92 | 328 | 0.838 | 4.04 | 3.31 |
| S4_pole_shape | `detection.level_1.stage_1_pole.max_width_to_height = 0.5` | reject | 0.527 | 0.964 (27/28) | 0.682 | 91 | 327 | 0.838 | 4.04 | 3.3 |
| S5_range15 | `geolocation.ground_plane.max_range_m = 15` | reject | 0.548 | 0.607 (17/28) | 0.576 | 45 | 155 | 0.727 | 3.38 | 1.57 |
| S6_height_2m | `geolocation.camera.height_m = 2.0` | **ACCEPT** | 0.5 | 0.964 (27/28) | 0.659 | 93 | 322 | 0.838 | 3.34 | 3.25 |
| S7_gmp_verifier | `geolocation.gmp_prior.enabled = True` | **ACCEPT** | 0.5 | 0.964 (27/28) | 0.659 | 90 | 303 | 0.828 | 0.0 | 3.06 |
| S8_consensus | `geolocation.dedup.has_luminaire_rule = consensus_2` | **ACCEPT** | 0.6 | 0.964 (27/28) | 0.74 | 71 | 303 | 0.828 | 0.0 | 3.06 |
| S9_zoom | `sampling.zoom.threshold = 0.1` | reject | 0.556 | 0.857 (24/28) | 0.674 | 87 | 303 | 0.828 | 0.0 | 3.06 |

## Reasons

- **S1_distractors** (JC 2026-11-04 (iter_002)): proxy F1 0.463 -> 0.528 (+0.065, need >= 0.03)
- **S2_crop_height** (JC 2026-11-04 (iter_003, OD-011 b)): proxy F1 0.528 -> 0.574 (+0.046, need >= 0.03)
- **S3_crop_above** (JC 2026-11-06 (image 939: fixture above a partial pole box)): proxy F1 0.574 -> 0.674 (+0.100, need >= 0.03)
  - sweep: 0.25 → F1 0.597 (P 0.433, R 0.964), 0.5 → F1 0.637 (P 0.475, R 0.964), 0.75 → F1 0.674 (P 0.518, R 0.964), 1.0 → F1 0.674 (P 0.518, R 0.964)
- **S4_pole_shape** (JC 2026-11-04 (iter_004)): proxy F1 0.674 -> 0.682 (+0.008, need >= 0.03)
- **S5_range15** (JC 2026-11-04 (iter_005)): lost 10 JC-accepted lights (max 2); GMP coverage dropped 0.111 (max 0.02); GMP median 4.04 -> 3.38 m (+0.66, need >= 0.5)
- **S6_height_2m** (OD-005 / OD-010 (GMP-implied camera height; JC: GMP for 'right location and tuning')): GMP median 4.04 -> 3.34 m (+0.70, need >= 0.5)
- **S7_gmp_verifier** (JC 2026-11-04 (OD-010)): JC design decision; applied unless a guard fails
- **S8_consensus** (JC 2026-11-06 (multi-angle agreement, 'use cautiously')): proxy F1 0.659 -> 0.740 (+0.081, need >= 0.03)
- **S9_zoom** (JC 2026-11-06 (zoomed pole-top images; up to 800 requests incl. Barre St)): lost 3 JC-accepted lights (max 2); proxy F1 0.740 -> 0.674 (-0.066, need >= 0.03)
  - sweep: 0.1 → F1 0.674 (P 0.556, R 0.857), 0.15 → F1 0.665 (P 0.558, R 0.821), 0.2 → F1 0.667 (P 0.579, R 0.786), 0.25 → F1 0.656 (P 0.606, R 0.714), 0.3 → F1 0.632 (P 0.621, R 0.643)

## Accepted changes (final provisional config)

- `detection.level_1.stage_2_luminaire.distractor_queries = ['utility pole crossarm', 'electrical transformer', 'power line insulator', 'top of a wooden utility pole']`
- `detection.level_1.stage_2_luminaire.crop.width_rule = 0.6x_bbox_height`
- `detection.level_1.stage_2_luminaire.crop.extend_above_frac = 0.75`
- `geolocation.camera.height_m = 2.0`
- `geolocation.gmp_prior.enabled = True`
- `geolocation.dedup.has_luminaire_rule = consensus_2`

## Limits of the proxy

- Light recall only counts the 27 lights JC accepted among poles C5 called lit. Lights on poles never called lit are invisible to it; review `lit_unlabelled` assets in the review tool.
- GMP agreement says nothing about city-owned standards (not in GMP).
- After the GMP verifier, GMP median distance is ~0 by construction and is not a localization measure.

## S9 zoom (2026-11-06) — rejected by the pre-registered rule; cause found

438 zoom images were fetched (303 main + 135 Barre St; 782 of JC's 800 approved requests, $0). On the main corridor, using the zoom light score as the call lost 3–4 of JC's 28 lights at every threshold (F1 0.632–0.674 vs 0.740), so S9 is **rejected** and the final config stays at S8.

**Cause:** aim, not the model. The zoom images of the lost lights are mis-aimed: pole at the frame edge with the top cut off (assets 122, 0), a house (88), sky (24). Zoom was aimed from the pole's map position, which can be several metres off, while a 30° frame at ~12 m spans only ±3 m. Where the aim is right, zoom separates lights well: JC's lights average a zoom score of 0.31 vs 0.10 over all poles.

**Proposed fix (needs new approval, ~440 requests):** aim each zoom at the pole's direction as seen in its own best sighting (pixel → azimuth, no position error), from that sighting's pano.

## Barre St exploration (final S8 config, unchanged; observations only)

| | Main corridor | Barre St |
|---|---|---|
| Images | 1,092 | 344 |
| Predicted poles | 303 | 135 |
| Lit | 71 | 37 |
| GMP poles within 10 m | 0.828 (of 99) | 0.85 (of 40) |
| Assets per GMP pole | 3.06 | 3.38 |

Pole finding transfers to an untuned street at the same rate. Light calls on Barre St are unreviewed (review run `apply_chain_001/montpelier_barre`).
