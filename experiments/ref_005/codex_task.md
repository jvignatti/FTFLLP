You are refining a streetlight-inventory pipeline (Python, repo at the current directory) under a strict
methodology. Read `docs/technical/06_refinement_protocol.md` first. This is iteration ref_005.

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

ORCHESTRATOR GUIDANCE (from the decisions above, never from hidden-set numbers):
- The zoom light threshold (`sampling.zoom.threshold`) has been decided three times: 0.15 (ACCEPT, ref_002), 0.20 (MISS, ref_003) and 0.10 (MISS, ref_004). Do not change it again unless your change is something else that makes a new threshold necessary.
- Look at WHY the failing poles fail (open their images) and change the mechanism, not a dial. Levers not yet tried:
  - what Stage 2 looks for: luminaire / distractor query wording, on the 90° crops or on the zoom frame
  - where in the zoom frame a light box may be: a fixture sits at the pole top or at the end of an arm, not on spans of wire or on trees
  - zoom frames where the pole is not centred (mis-aimed zoom): fall back to the 90° call instead of trusting the zoom
  - how the zoom evidence and the multi-view 90° evidence are combined into one call per pole
  - dropping weak pole detections that are not poles at all (e.g. a pole-score floor)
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