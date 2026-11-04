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
