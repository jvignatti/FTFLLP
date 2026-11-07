You are refining a streetlight-inventory pipeline (Python, repo at the current directory) under a strict
methodology. Read `docs/technical/06_refinement_protocol.md` first. This is iteration ref_008.

GOAL: improve the light call (does a detected pole carry a street light?) on the DEV set, which is YOUR OWN
earlier labels of poles. Current DEV: precision 0.2857, recall 0.5,
F1 0.3636 (tp 6, fp 15, fn 6).

RULES (violations are rejected and count as a miss):
1. Make exactly ONE change: one config key, or one focused code change implementing one idea. No bundles.
2. Edit only under src/ (never src/evaluation/), config/ (never config/evaluation.yaml), or tests/ (never
   tests/test_isolation.py or tests/test_secrets.py). Do not edit docs/, experiments/, data/.
3. Only Apache-2.0 / MIT / BSD dependencies; do not install new packages unless that is your one change and the
   licence is stated.
4. Do not look for, open or infer any human labels, holdout, ground truth or exam files. Score only with
   `D:\Personal\FTFLLP\.venv\Scripts\python.exe -m src.refine.devset eval` (runs the pipeline on the current code and prints DEV metrics + failures).
5. Keep `D:\Personal\FTFLLP\.venv\Scripts\python.exe -m pytest -q` passing.
6. No API calls to Google (images are cached locally); do not change sampling of new imagery.
7. Submit only a change that IMPROVES DEV F1 over the current value. Try as many candidate ideas as you like on
   DEV (revert each one you discard), keep the single best. If nothing improves DEV, revert everything and reply
   with single_change "NONE" (that round counts as a miss).

Previous iterations (decided by the orchestrator on a hidden set; numbers not shown):
- ref_002: Enabled cached zoom-image light classification. Tests: 48 passed, 1 skipped, 8 setup errors caused by temporary-directory permissions; full-suite pass remains unverified. -> ACCEPT
- ref_003: Raised zoom light-confidence threshold. DEV F1 declined. Tests: 48 passed, 1 skipped, 8 temporary-directory permission errors; retry also blocked by permissions. -> MISS
- ref_004: Lowered the cached zoom-image light-confidence threshold. Tests: 48 passed, 1 skipped, 8 temporary-directory permission setup errors; workspace-local retry also blocked. Full-suite pass remains unveri -> MISS
- ref_005: NONE -> REJECTED_PROTOCOL
- ref_006: Zoom aim policy: map_position -> sighting_azimuth (re-aimed zoom images from each pole pixel azimuth in its own sighting) -> MISS
- ref_007: Use pinned OWLv2-large for zoom fixture scoring only. Apache-2.0; loaded offline. Tests: 56 passed, 1 skipped with process-local directory-permission workaround; unmodified pytest remains blocked by 8 -> MISS

ORCHESTRATOR GUIDANCE (from the decisions above, never from hidden-set numbers):
- The zoom light threshold (`sampling.zoom.threshold`) has been decided three times: 0.15 (ACCEPT, ref_002), 0.20 (MISS, ref_003) and 0.10 (MISS, ref_004). Do not change it again unless your change is something else that makes a new threshold necessary.
- ref_005: zoom/multi-view fusion, a spatial filter on the zoom light box, and a pole-score floor were tried on DEV and did not improve it.
- Phase 2 (OD-019): re-aimed zoom images (`sampling.zoom.aim: sighting_azimuth`) were decided in ref_006: MISS (they raised YOUR DEV F1 but were rejected on the hidden set). The accepted config still uses `aim: map_position`. Do not resubmit the aim switch by itself.
- Levers from your own advisory proposals (experiments/advise_001), one per iteration:
  - P06: OWLv2-large as the zoom fixture scorer was decided in ref_007: MISS. Do not resubmit it alone.
  - P09: recompute the light call after GMP merging from the merged members' sightings, instead of OR-ing the pre-merge calls
  - P11: Grounding DINO (IDEA-Research/grounding-dino-base, Apache-2.0) as the fixture scorer; pin the revision and state the licence
  - P05: a better rule for combining zoom evidence with multi-view 90° evidence (different from ref_005's attempt)
- Model weights are pre-downloaded and licence-checked (Apache-2.0); your sandbox may have no network, so load them offline:
  - OWLv2-large: Hugging Face cache, revision 95e26936e865f87db1742128404b3c035d47d89d (`from_pretrained("google/owlv2-large-patch14-ensemble", revision=..., local_files_only=True)`)
  - Grounding DINO base: local folder `D:/Personal/FTFLLP_models/grounding-dino-base` (revision 12bdfa3120f3e7ec7b434d90674b3396eccf88eb); pin both in config
- One idea per iteration. Keep it only if it improves DEV F1.

DEV failure breakdown: 10 called lit but you labeled it not_pole, 6 missed light, 5 called lit but you labeled it no_light.
Current DEV failures (first 40; open the images to see why):
- D007: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P027_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P027_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P027_s2.jpg
- D016: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P050_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P050_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P050_s2.jpg
- D037: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P080_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P080_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P080_s2.jpg
- D050: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P101_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P101_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P101_s2.jpg
- D073: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P129_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P129_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P129_s2.jpg
- D075: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P131_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P131_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P131_s2.jpg
- D077: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P137_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P137_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P137_s2.jpg
- D081: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P143_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P143_s1.jpg
- D095: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P166_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P166_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P166_s2.jpg
- D100: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P171_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P171_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P171_s2.jpg
- D101: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P172_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P172_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P172_s2.jpg
- D102: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P175_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P175_s1.jpg
- D112: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P188_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P188_s1.jpg
- D122: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P199_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P199_s1.jpg
- D131: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P210_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P210_s1.jpg
- D134: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P213_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P213_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P213_s2.jpg
- D137: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P218_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P218_s1.jpg
- D138: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P219_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P219_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P219_s2.jpg
- D140: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P225_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P225_s1.jpg
- D146: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P232_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P232_s1.jpg
- D149: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P235_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P235_s1.jpg

Pipeline facts: Stage 1 OWLv2 pole boxes; Stage 2 OWLv2 luminaire queries on a crop of the upper pole
(config detection.level_1.stage_2_luminaire); zoom images per pole exist (sampling.zoom, threshold null = off);
per-pole call = multi-view consensus (geolocation.dedup.has_luminaire_rule); accepted changes are in
config/accepted_overrides.yaml. Detection results are cached by config, so detection changes take a few minutes.

When done, reply with the JSON schema: what single change you made, the variable, before/after values,
hypothesis, files changed, and DEV metrics before/after from devset eval.