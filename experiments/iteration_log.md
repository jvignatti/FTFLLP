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

## Provisional overnight chain pre-registered — 2026-11-06

JC asked to "revisit, re-create iterations, use my last approvals, and run overnight", after reviewing all 111 C5 predicted-lit poles (light call only; positions not checked; passed-over = can't tell). Official iterations still need GT, so `config/overnight_chain.yaml` defines a **provisional chain**: S1 distractors, S2 crop width from height, S3 crop extended above the box (sweep 0.25/0.5/0.75/1.0; JC's image 939), S4 pole shape, S5 range 15 m, S6 camera height 2.0 m, S7 GMP verifier, S8 multi-view consensus ("use cautiously"). Each step is the previous accepted state + one change.

Decisions use proxy rules fixed before the run: light = JC audit labels, frozen at start (hash in chain.json); poles/position = GMP agreement. The reviewed poles form an AUDIT set (OD-014 b, AGENT-ASSUMED pending JC). No API calls. AGENT-DECIDED, pending JC review.

## ref_002 — 2026-11-06 — ACCEPT

- **Change (Codex):** Enabled cached zoom-image light classification. Tests: 48 passed, 1 skipped, 8 setup errors caused by temporary-directory permissions; full-suite pass remains unverified.
- **Variable:** sampling.zoom.threshold (null → 0.15)
- **DECIDE:** precision 0.5357 [0.358, 0.705], recall 0.8824 [0.657, 0.967], F1 0.6667
- **Rule:** DECIDE F1 0.6522 -> 0.6667 (+0.0145, need >= 0.01); recall drop +0.0000 (max 0.02); GMP coverage drop +0.0000 (max 0.02)
- **State:** current ref_002, iterations used 1, consecutive misses 0, stop None
- AGENT-DECIDED, pending JC review.

## ref_003 — 2026-11-06 — MISS

- **Change (Codex):** Raised zoom light-confidence threshold. DEV F1 declined. Tests: 48 passed, 1 skipped, 8 temporary-directory permission errors; retry also blocked by permissions.
- **Variable:** sampling.zoom.threshold (0.15 → 0.20)
- **DECIDE:** precision 0.5417 [0.351, 0.721], recall 0.7647 [0.527, 0.904], F1 0.6341
- **Rule:** DECIDE F1 0.6667 -> 0.6341 (-0.0326, need >= 0.01); recall drop +0.1177 (max 0.02); GMP coverage drop +0.0000 (max 0.02)
- **State:** current ref_002, iterations used 2, consecutive misses 1, stop None
- AGENT-DECIDED, pending JC review.

## Process change — 2026-11-06, before ref_004 (orchestrator)  [date corrected per ref_004 audit; was mislabelled 2026-11-07 (UTC)]

In ref_003 Codex submitted a change that its own DEV evaluation showed was worse (F1 0.3636 → 0.3333); DECIDE confirmed it (MISS). From ref_004 on, the Codex task brief adds rule 7: submit only a change that improves DEV F1; try and revert candidates on DEV; reply NONE if nothing improves (counts as a miss). Selection stays on DEV (Codex's own labels); DECIDE remains the only decision set.

## ref_004 — 2026-11-06 — MISS

- **Change (Codex):** Lowered the cached zoom-image light-confidence threshold. Tests: 48 passed, 1 skipped, 8 temporary-directory permission setup errors; workspace-local retry also blocked. Full-suite pass remains unverified.
- **Variable:** sampling.zoom.threshold (0.15 → 0.10)
- **DECIDE:** precision 0.5 [0.332, 0.668], recall 0.8824 [0.657, 0.967], F1 0.6383
- **Rule:** DECIDE F1 0.6667 -> 0.6383 (-0.0284, need >= 0.01); recall drop +0.0000 (max 0.02); GMP coverage drop +0.0000 (max 0.02)
- **State:** current ref_002, iterations used 3, consecutive misses 2, stop None
- AGENT-DECIDED, pending JC review.

## ref_005 — 2026-11-06 — REJECTED_PROTOCOL

- **Change (Codex):** NONE
- **Variable:** None retained (Baseline code → Baseline code; all candidates reverted, git diff clean)
- **DECIDE:** precision None None, recall None None, F1 None
- **Rule:** guard failed: {"codex_returncode_0": true, "protected_refs_in_codex_log": [], "files_changed": [], "forbidden_files": [], "non_empty_change": false, "tests_pass": true, "tests_run_by": "orchestrator, outside Codex's sandbox (authoritative; Codex's in-sandbox count can differ because the unelevated sandbox blocks pytest temp dirs)", "one_change_declared": true, "one_change_reviewed_by_orchestrator": "PASS", "auto_pass": false, "orchestrator_note": "Codex reply NONE (rule 7): tried zoom/multi-view fusion, spatial filtering of the zoom light box, and a pole-score floor on DEV; none improved DEV F1; all reverte
- **State:** current ref_002, iterations used 4, consecutive misses 3, stop 3_CONSECUTIVE_MISSES
- AGENT-DECIDED, pending JC review.

**ref_005 clarification:** the `REJECTED_PROTOCOL` label above comes from the guard's empty-change check. Codex replied `NONE` under rule 7 after trying three mechanisms on DEV (fusing zoom and multi-view evidence, spatial filtering of the zoom light box, a pole-score floor), and none improved DEV F1. Rule 7 counts that as a miss. Third consecutive miss → **STOP (OD-018)**. The audit returned PASS.

## ref_006 — 2026-11-07 — MISS

- **Change (orchestrator, directed by JC — OD-019):** Zoom aim policy: map_position -> sighting_azimuth (re-aimed zoom images from each pole pixel azimuth in its own sighting)
- **Variable:** sampling.zoom.aim (map_position → sighting_azimuth)
- **DECIDE:** precision 0.5 [0.314, 0.686], recall 0.7059 [0.469, 0.867], F1 0.5854
- **Rule:** DECIDE F1 0.6667 -> 0.5854 (-0.0813, need >= 0.01); recall drop +0.1765 (max 0.02); GMP coverage drop +0.0000 (max 0.02)
- **State:** current ref_002, iterations used 5, consecutive misses 1, stop None
- AGENT-DECIDED, pending JC review.

## ref_007 — 2026-11-07 — MISS

- **Change (Codex):** Use pinned OWLv2-large for zoom fixture scoring only. Apache-2.0; loaded offline. Tests: 56 passed, 1 skipped with process-local directory-permission workaround; unmodified pytest remains blocked by 8 temporary-directory setup errors.
- **Variable:** zoom fixture scorer model (google/owlv2-base-patch16-ensemble@cfd3195ba4ea9592eec887ded089f4c08eff231d → google/owlv2-large-patch14-ensemble@95e26936e865f87db1742128404b3c035d47d89d)
- **DECIDE:** precision 0.5833 [0.388, 0.755], recall 0.8235 [0.59, 0.938], F1 0.6829
- **Rule:** DECIDE F1 0.6667 -> 0.6829 (+0.0162, need >= 0.01); recall drop +0.0589 (max 0.02); GMP coverage drop +0.0000 (max 0.02)
- **State:** current ref_002, iterations used 6, consecutive misses 2, stop None
- AGENT-DECIDED, pending JC review.

## ref_008 — 2026-11-07 — REJECTED_PROTOCOL

- **Change (Codex):** NONE
- **Variable:** None retained (Original zoom light-call rule → Unchanged; all candidates reverted; working tree clean.)
- **DECIDE:** precision None None, recall None None, F1 None
- **Rule:** guard failed: {"codex_returncode_0": true, "protected_refs_in_codex_log": [], "files_changed": [], "forbidden_files": [], "non_empty_change": false, "tests_pass": true, "tests_run_by": "orchestrator, outside Codex's sandbox (authoritative; Codex's in-sandbox count can differ because the unelevated sandbox blocks pytest temp dirs)", "one_change_declared": true, "one_change_reviewed_by_orchestrator": "PASS", "auto_pass": false, "orchestrator_note": "Codex reply NONE (rule 7): four fusion/verification candidates on DEV scored F1 0.3429, 0.2222, 0.3529, 0.2609 vs baseline 0.3636; all reverted; empty diff. Count
- **State:** current ref_002, iterations used 7, consecutive misses 3, stop 3_CONSECUTIVE_MISSES
- AGENT-DECIDED, pending JC review.

**ref_008 clarification:** the `REJECTED_PROTOCOL` label above comes from the guard's empty-change check. Codex replied `NONE` under rule 7 after four fusion/verification rules failed to improve DEV (F1 0.3429, 0.2222, 0.3529, 0.2609 vs 0.3636). Rule 7 counts that as a miss: third consecutive miss in phase 2 → **STOP**. No phase-2 change was accepted; best state remains ref_002; EXAM not read again (PD-004 disposition). Report: `docs/technical/08_phase2_report.md`.
