# ref_003 — MISS

**Change (Codex):** Raised zoom light-confidence threshold. DEV F1 declined. Tests: 48 passed, 1 skipped, 8 temporary-directory permission errors; retry also blocked by permissions.

**Variable:** sampling.zoom.threshold (0.15 → 0.20)

**Hypothesis:** Stronger confidence would remove false positives while retaining true lights. Evaluation removed seven false positives but lost two true positives.

**Decision rule:** {'min_f1_gain': 0.01, 'max_recall_drop': 0.02, 'max_gmp_coverage_drop': 0.02}

- DECIDE F1 0.6667 -> 0.6341 (-0.0326, need >= 0.01)
- recall drop +0.1177 (max 0.02)
- GMP coverage drop +0.0000 (max 0.02)

**State after:** current = ref_002; iterations used 2; consecutive misses 1; stop = None

AGENT-DECIDED (mechanical rule), pending JC review.
