# explore_001 — pre-GT candidates vs iter_001

Each candidate = iter_001 + exactly one change (`config/candidates.yaml`). **Not iterations:** no accept/reject until JC's ground truth exists.
GMP poles are a pipeline input (OD-010), so these are agreement diagnostics, not accuracy. 99 GMP poles lie within 30 m of the corridor; city-owned standards are not in GMP.

| Candidate | Assets | Lit | Assets / GMP pole | GMP poles hit ≤10 m | Median dist to GMP (m) | Assets >15 m from any GMP | Median offset from centreline (m) | Detections located |
|---|---|---|---|---|---|---|---|---|
| iter_001 | 328 | 118 | 3.31 | 0.838 | 4.04 | 160 | 12.8 | 0.234 |
| C1_distractors | 328 | 89 | 3.31 | 0.838 | 4.04 | 160 | 12.8 | 0.234 |
| C2_crop_height | 328 | 124 | 3.31 | 0.838 | 4.04 | 160 | 12.8 | 0.234 |
| C3_pole_shape | 327 | 117 | 3.3 | 0.838 | 4.04 | 157 | 12.8 | 0.257 |
| C4_range15 | 155 | 60 | 1.57 | 0.727 | 3.38 | 48 | 9.2 | 0.088 |
| C5_gmp_verifier | 304 | 111 | 3.07 | 0.838 | 0.0 | 160 | 12.5 | 0.234 |
| C6_height_2m | 322 | 116 | 3.25 | 0.838 | 3.34 | 153 | 11.3 | 0.287 |

## Changes

- **iter_001**: baseline (reference)
- **C1_distractors**: Stage 2: luminaire must beat distractor queries on the same box
- **C2_crop_height**: luminaire crop width 1.6x pole bbox width -> 0.6x pole bbox height (OD-011 b)
- **C3_pole_shape**: drop pole boxes wider than 0.5x their height
- **C4_range15**: ground-plane max range 30 m -> 15 m
- **C5_gmp_verifier**: GMP verifier: snap assets within 10 m onto GMP poles, flag challenges
- **C6_height_2m**: camera height 2.5 m -> 2.0 m (implied by GMP-verified sightings in iter_001, OD-005)

## GMP verifier status (C5)

- unverified: 182
- verified: 67
- challenge: 39
- gmp_position_challenged: 16

## JC's flagged false positives (assets 1, 49, 243, 323; lit in iter_001)

| Candidate | 1 | 49 | 243 | 323 | Lit changes vs iter_001 |
|---|---|---|---|---|---|
| C1 distractors | still lit (0.198) | still lit (0.214) | **fixed** (0.004) | **fixed** (0.010) | 29 lit → unlit, 0 unlit → lit |
| C2 crop height | still lit (0.292) | still lit (0.197) | still lit (0.260) | **fixed** (0.096) | 15 lit → unlit, 21 unlit → lit |

## Reading (agent, not a decision)

- **C1:** only removes lit calls (29), including 2 of JC's 4. Asset 1 (transformer box) and 49 survive, so the distractor wording does not yet cover them.
- **C2:** reshuffles lit calls in both directions (15 off, 21 on). That is expected if wider crops reach real arm fixtures, but it can only be judged with GT.
- **C4:** halves assets (328 → 155) and pulls them toward the road (median offset 12.8 → 9.2 m, GMP distance 4.04 → 3.38 m), but GMP coverage drops 0.84 → 0.73. It trades recall for position.
- **C6** (h = 2.0 m) improves every position number (GMP distance 4.04 → 3.34 m, offset 12.8 → 11.3 m) without losing coverage. This is the cleanest localization signal.
- **C5** drags 89 assets onto 67 GMP poles, plus 16 poles whose detections sit > 5 m off. 39 challenges (seen from ≥ 3 panos, no GMP pole within 10 m) are candidates for city-owned standards or GMP gaps. 182 unverified single-view assets remain the main noise.
- **No candidate fixes over-prediction:** about 3.3 assets per GMP pole, 160 assets > 15 m from any GMP pole. These are mostly far single sightings and non-pole detections.

## JC review of C5 predicted-lit poles (2026-11-06; audit labels, not GT; descriptive only per OD-014)

JC reviewed all 111 poles C5 calls lit, for the light call only (positions not checked): **27 accept, 51 no light, 22 not a pole, 11 can't tell** (passed over; backfilled as `unsure` on JC's word). **Stage 2 precision on reviewed = 27/100 = 0.27**, below the 0.50 floor.

| | accept | no_light | not_pole |
|---|---|---|---|
| median pole box (px) | 76×324 | 46×253 | 21×131 |
| mean pole score | 0.61 | 0.59 | 0.33 |
| GMP pole nearby (verified / position-challenged) | 22/27 | 35/51 | 3/22 |
| median range of best sighting | 15.1 m | 18.9 m | 15.5 m |

- Luminaire score ranks lights reasonably (AUC 0.81), but precision tops out around 0.6 at any cut-off.
- On JC's labels: C1 (distractors) gives precision 0.34 (drops 20 no-light, 4 not-pole, loses 2 accepts); C2 (crop from height) gives 0.32 (drops 9 no-light, 6 not-pole, keeps all accepts).
- **Not a pole:** thin, low-score boxes with no GMP pole. Separable.
- **No light:** real poles seen small and far; the fixture is a few pixels at 640 px / FOV 90°. This is a resolution limit, not a prompt problem.
