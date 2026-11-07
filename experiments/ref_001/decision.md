# ref_001 — reference for the AI refinement phase

**State:** chain_001 final configuration (S8): distractor queries, crop width 0.6× pole height, crop +0.75× above the box, camera height 2.0 m, GMP verifier, multi-view consensus. Applied unchanged to Berlin St / River St (`apply_chain_001/montpelier_main`).

**Exam built (OD-016):** 127 human-labelled poles from JC's two review rounds (4 self-conflicts resolved latest-wins), split by 200 m corridor blocks: DECIDE 17 lights / 26 no light / 12 not a pole / 2 unsure; EXAM 17 / 22 / 24 / 7. Stored outside the repo (`$FTFLLP_HOLDOUT_DIR`), hash registered, readable only by `src/evaluation/holdout.py` (isolation tests).

**DECIDE score (reference):**

| Metric | Value | Wilson 95% |
|---|---|---|
| Precision | 0.517 (15/29) | 0.344–0.686 |
| Recall | 0.882 (15/17) | 0.657–0.967 |
| F1 | 0.652 | |

False lights: 12 on poles JC marked "no light", 2 on "not a pole". **Target:** 0.98 / 0.98 (OD-016). EXAM not scored.
