# ref_006 — MISS

**Change (orchestrator, directed by JC — OD-019):** Zoom aim policy: map_position -> sighting_azimuth (re-aimed zoom images from each pole pixel azimuth in its own sighting)

**Variable:** sampling.zoom.aim (map_position → sighting_azimuth)

**Hypothesis:** S9 showed mis-aimed 30-degree zooms (house/sky/half pole) losing real lights; aiming from the pixel azimuth centres the pole, so the zoom light score reflects the actual pole top.

**Decision rule:** {'min_f1_gain': 0.01, 'max_recall_drop': 0.02, 'max_gmp_coverage_drop': 0.02}

- DECIDE F1 0.6667 -> 0.5854 (-0.0813, need >= 0.01)
- recall drop +0.1765 (max 0.02)
- GMP coverage drop +0.0000 (max 0.02)

**State after:** current = ref_002; iterations used 5; consecutive misses 1; stop = None

AGENT-DECIDED (mechanical rule), pending JC review.
