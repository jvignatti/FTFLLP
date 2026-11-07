# ref_002 — ACCEPT

**Change (Codex):** Enabled cached zoom-image light classification. Tests: 48 passed, 1 skipped, 8 setup errors caused by temporary-directory permissions; full-suite pass remains unverified.

**Variable:** sampling.zoom.threshold (null → 0.15)

**Hypothesis:** Higher-resolution zoom imagery can recover visible fixtures missed by upper-pole crops and improve light-call F1.

**Decision rule:** {'min_f1_gain': 0.01, 'max_recall_drop': 0.02, 'max_gmp_coverage_drop': 0.02}

- DECIDE F1 0.6522 -> 0.6667 (+0.0145, need >= 0.01)
- recall drop +0.0000 (max 0.02)
- GMP coverage drop +0.0000 (max 0.02)

**State after:** current = ref_002; iterations used 1; consecutive misses 0; stop = None

AGENT-DECIDED (mechanical rule), pending JC review.
