# Iteration Log

Chronological, human-readable record of every iteration, accepted or rejected. One entry per iteration. Exhaustion rationales and JC's go/no-go decisions are recorded here.

---

## Pre-registration — 2026-11-04 (before iter_001; no results exist)

Recorded at JC's request, so these choices are visible parameters, not hidden ones:

- **iter_003 threshold grid:** 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30.
- **iter_003 selection rule:** highest VAL luminaire recall among thresholds with VAL precision ≥ 0.50; exact recall tie → the higher threshold (fewer false positives at equal recall). Implemented in `src/pipeline/iterate.py` `_select`.
- **iter_005 eps grid:** 3, 5, 8 m; selection by VAL F1 (runbook).
- **`geolocation.dedup.triangulated_weight: 2.0`:** chosen by CC; the design only says triangulated sightings count more. It has no effect until triangulation runs, so it belongs with iter_002 and is recorded in every `config_snapshot.yaml` (geolocation.triangulated_weight and dedup). Testable later as one change.
- **Luminaire crop:** `width_rule: "1.6x_bbox_width"` (interpretation (a) of the spec). OD-011 gates iter_003 on JC's FN review.
- **Nested pole boxes:** OD-012; NMS confirmed class-agnostic, so no rerun needed.

## iter_001 — 2026-11-04

- **Change:** baseline: Level 1 OWLv2 two-stage, ground-plane range h=2.5 m, DBSCAN eps 5 m
- **Hypothesis:** Reference. Zero-shot OWLv2 finds most poles; ground-plane range gives a first localization read.
- **Result (VAL):** recall —, precision —, median — m, P90 — m
- **Decision:** NOT_EVALUATED — GT not registered. AGENT-DECIDED, pending JC review.
- **Seed / manifest / git:** 42 / 7f07be77a55b / 7f80c2cb80

## JC review of iter_001 + reorder — 2026-11-04

- **JC QA-map review:** assets 1, 49, 243, 323 are poles without a luminaire but were called lit; several positions are too far from where the poles are.
- **CC diagnosis:**
  - Stage 2 takes the best "street light" match anywhere in the crop. Bare pole tops, crossarms and a transformer scored 0.20–0.27, above the 0.15 threshold.
  - Positions: median asset offset from the centreline is 12.8 m (125/328 beyond 15 m), and 136 single-sighting assets have a median offset of 16 m. Only 13% of sightings are under 10 m range.
  - GMP-verified sightings imply a camera height of about 2.0 m, not 2.5 m.
  - The geometry code passes its independent tests, so this is not a coordinate bug.
- **JC decisions:** reorder iter_002–005 (distractors, crop height, pole shape, range 15 m); GMP as verifier (OD-010); crop (b) as iter_003 (OD-011). Previous iter_002–005 deferred with their pre-registered values.
- **Pre-GT exploration (explore_001):** each change run as iter_001 + one change, GMP-agreement diagnostics only, no decisions until GT exists.
