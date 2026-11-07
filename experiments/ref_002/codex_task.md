You are refining a streetlight-inventory pipeline (Python, repo at the current directory) under a strict
methodology. Read `docs/technical/06_refinement_protocol.md` first. This is iteration ref_002.

GOAL: improve the light call (does a detected pole carry a street light?) on the DEV set, which is YOUR OWN
earlier labels of poles. Current DEV: precision 0.1667, recall 0.1667,
F1 0.1667 (tp 2, fp 10, fn 10).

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

Previous iterations (decided by the orchestrator on a hidden set; numbers not shown):
- (none yet)

Current DEV failures (first 40; open the images to see why):
- D002: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P007_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P007_s1.jpg
- D016: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P050_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P050_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P050_s2.jpg
- D019: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P053_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P053_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P053_s2.jpg
- D026: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P063_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P063_s1.jpg
- D048: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P097_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P097_s1.jpg
- D052: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P103_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P103_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P103_s2.jpg
- D074: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P130_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P130_s1.jpg
- D077: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P137_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P137_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P137_s2.jpg
- D081: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P143_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P143_s1.jpg
- D087: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P154_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P154_s1.jpg
- D100: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P171_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P171_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P171_s2.jpg
- D102: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P175_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P175_s1.jpg
- D111: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P187_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P187_s1.jpg
- D116: your label `not_pole`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P193_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P193_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P193_s2.jpg
- D121: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P198_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P198_s1.jpg
- D131: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P210_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P210_s1.jpg
- D132: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P211_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P211_s1.jpg
- D137: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P218_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P218_s1.jpg
- D138: your label `light`, pipeline called it NOT lit; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P219_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P219_s1.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P219_s2.jpg
- D142: your label `no_light`, pipeline called it LIT; images: D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P228_zoom.jpg, D:\Personal\FTFLLP\data\processed\refine\label_002\stage\P228_s1.jpg

Pipeline facts: Stage 1 OWLv2 pole boxes; Stage 2 OWLv2 luminaire queries on a crop of the upper pole
(config detection.level_1.stage_2_luminaire); zoom images per pole exist (sampling.zoom, threshold null = off);
per-pole call = multi-view consensus (geolocation.dedup.has_luminaire_rule); accepted changes are in
config/accepted_overrides.yaml. Detection results are cached by config, so detection changes take a few minutes.

When done, reply with the JSON schema: what single change you made, the variable, before/after values,
hypothesis, files changed, and DEV metrics before/after from devset eval.