# ref_004 — MISS

**Change (Codex):** Lowered the cached zoom-image light-confidence threshold. Tests: 48 passed, 1 skipped, 8 temporary-directory permission setup errors; workspace-local retry also blocked. Full-suite pass remains unverified.

**Variable:** sampling.zoom.threshold (0.15 → 0.10)

**Hypothesis:** A lower threshold recovers weakly scored lights sufficiently to improve DEV F1.

**Decision rule:** {'min_f1_gain': 0.01, 'max_recall_drop': 0.02, 'max_gmp_coverage_drop': 0.02}

- DECIDE F1 0.6667 -> 0.6383 (-0.0284, need >= 0.01)
- recall drop +0.0000 (max 0.02)
- GMP coverage drop +0.0000 (max 0.02)

**State after:** current = ref_002; iterations used 3; consecutive misses 2; stop = None

AGENT-DECIDED (mechanical rule), pending JC review.
