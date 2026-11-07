# ref_007 — MISS

**Change (Codex):** Use pinned OWLv2-large for zoom fixture scoring only. Apache-2.0; loaded offline. Tests: 56 passed, 1 skipped with process-local directory-permission workaround; unmodified pytest remains blocked by 8 temporary-directory setup errors.

**Variable:** zoom fixture scorer model (google/owlv2-base-patch16-ensemble@cfd3195ba4ea9592eec887ded089f4c08eff231d → google/owlv2-large-patch14-ensemble@95e26936e865f87db1742128404b3c035d47d89d)

**Hypothesis:** The larger model recognizes more fixtures in cached zoom imagery.

**Decision rule:** {'min_f1_gain': 0.01, 'max_recall_drop': 0.02, 'max_gmp_coverage_drop': 0.02}

- DECIDE F1 0.6667 -> 0.6829 (+0.0162, need >= 0.01)
- recall drop +0.0589 (max 0.02)
- GMP coverage drop +0.0000 (max 0.02)

**State after:** current = ref_002; iterations used 6; consecutive misses 2; stop = None

AGENT-DECIDED (mechanical rule), pending JC review.
