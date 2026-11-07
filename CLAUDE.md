# CLAUDE.md — FTFLLP Project Instructions

## What This Project Is

FTFLLP (luminary project) is an open-source proof of concept that builds a public streetlight inventory from street-level imagery. Vermont has no statewide database of public lighting assets. This project tests whether one can be generated automatically from Google Street View (GSV) imagery and verified by GIS engineers, instead of collected by hand.

Phase 1 goal: prove or kill the concept on one corridor in Montpelier, then retest it in 2–3 other towns, including one rural area, without changing anything in between.

This is a methodology-driven system. It follows the FTFLFD discipline: one change per iteration, frozen benchmarks, full lineage, every failure logged. The aim is to open the road for a team, not to ship a product. Whoever picks this up should be able to see exactly what was tried, what worked, and why.

## AI Refinement Phase (from 2026-11-06)

Before any refinement work, read `docs/technical/06_refinement_protocol.md`: it governs this phase (roles, DECIDE/EXAM holdout, per-stage commits, stop rules). Where it conflicts with the rules below, it wins, by JC's decisions OD-015 … OD-018:
- Codex (OpenAI) may see Street View images, label them and tune the pipeline; Claude Code orchestrates and guards the method.
- JC's 127 reviewed poles are exam material in `$FTFLLP_HOLDOUT_DIR`, read only by `src/evaluation/`, with the same isolation as ground truth.
- Fine-tuning on AI labels of non-exam poles is allowed after a written zero-shot exhaustion note.

## Core Principles (Non-Negotiable)

1. **One change per iteration.** Every iteration changes exactly one thing: one model, one threshold, one sampling parameter, one geolocation method, or one dedup parameter. Never two.
2. **Ground truth never touches the pipeline.** Reference coordinates are read only by `src/evaluation/`. No other module may import, read, or know the path of ground-truth files. This is enforced by a test, not by trust. See Ground Truth Isolation.
3. **Recall-prioritized with a precision floor.** A missed streetlight costs a GIS engineer a field search. A false positive costs them one click to delete. Primary metric: luminaire recall. Precision must stay at or above the floor in `config/evaluation.yaml`.
4. **Boring models first.** Zero-shot open-vocabulary detection first. Then stronger zero-shot models. Fine-tuning only after documented exhaustion, and only on labels produced by this project's own audit loop.
5. **Frozen benchmarks.** Benchmark areas (other towns, rural) are run once per phase, log only. Their results never influence any parameter.
6. **Log like a scientist.** Every iteration logs what changed, why, the hypothesis, the result, the seed, the data hashes, and the config versions. Rejected iterations are entries too.
7. **Full reproducibility.** Every run is reproducible from: image manifest hash, config versions, model weights identifier and revision, git SHA, seed. Missing any one makes the experiment invalid.
8. **Open-source clean.** Only dependencies and model weights whose licenses permit redistribution under Apache 2.0 enter the pipeline. Check the license before adding anything. See Licensing Rules.

## Hard Blockers (Cannot Run iter_001 Without These)

1. **Corridor geometry locked.** The Montpelier corridor (Berlin Street to US-2 / River Street, ~3 miles) exported by JC from ArcGIS as GeoJSON (EPSG:4326) to `data/raw/corridors/montpelier_main.geojson`, SHA256 registered. Claude Code does not draw or infer the corridor.
2. **Ground truth exported and hashed, outside the repo.** JC exports reference points to the directory set by env var `FTFLLP_GT_DIR` (outside the repo tree). Only the SHA256 goes in `data/raw/file_hashes.json`. The file content is never copied into the repo, logs, notebooks, or prompts.
3. **Isolation test passes.** `tests/test_isolation.py` passes (see Ground Truth Isolation).
4. **Image manifest built and hashed.** GSV metadata pulled, panoramas deduplicated, images downloaded, `data/raw/images/manifest.parquet` written and hashed. All iterations on the same corridor use the same manifest unless the iteration's single change is sampling.
5. **Environment pinned.** Python 3.11, `requirements.txt`, CUDA build of torch verified on the RTX 3090 (`torch.cuda.is_available()` logged).
6. **PostGIS reachable.** `db/schema.sql` applied to the local PostGIS database. Connection string from env var `FTFLLP_PG_DSN`, never hardcoded.
7. **API keys from env only.** `GOOGLE_MAPS_API_KEY`, optional `TOMTOM_API_KEY`. Never in code, configs, logs, or commits.

## Asset Contract (v1.0 — LOCKED for Phase 1)

- **Asset unit:** one pole. One physical pole = one asset record, regardless of how many fixtures it carries.
- **Stage 1 class — `pole`:** any vertical pole in or along the public right-of-way that could carry a luminaire: wooden utility poles (with or without wires), metal light standards, decorative post-tops, signal poles with luminaire arms, high-mast poles.
- **Stage 2 attribute — `has_luminaire` (boolean):** the pole carries at least one street-lighting fixture visible in daytime imagery (cobra-head, LED flat-head, post-top lantern, floodlight aimed at the road).
- **`luminaire_count` (integer, default 1 when has_luminaire = true):** recorded, not used for matching. JC's working assumption is one luminaire per pole in Vermont; this could not be verified from public sources (see OD-004), so the schema keeps the count instead of baking in the assumption.
- **Positive asset for primary metric:** pole with `has_luminaire = true`.
- **Out of scope v1:** whether the light works (daytime imagery only), ownership, wattage, lamp type, wall/building-mounted lights, lights on private property set back from the road.
- **Known limitation:** GSV capture dates may differ from ground-truth dates. LED conversions and pole replacements create mismatches that look like errors. Capture date is stored on every observation and checked during false-negative review.

## Pipeline (Phase 1)

```
corridor GeoJSON
  → interpolate sample points (config/sampling.yaml)
  → GSV metadata (free) → dedupe by pano_id → pano list
  → GSV Static images, headings relative to road bearing
  → Stage 1: pole detection (zero-shot)          per image
  → Stage 2: luminaire classification on pole crop
  → geolocation: single-view ground-plane range  (baseline)
                 multi-view bearing triangulation (iteration)
                 monocular depth                  (Phase 2, Montpelier only)
  → DBSCAN dedup in local metric CRS → assets
  → PostGIS
  → evaluation vs ground truth (src/evaluation only)
  → enrichment: snap to VTrans LRS (primary) / TomTom (optional)
```

Enrichment runs after evaluation and never changes asset coordinates used for accuracy metrics.

## Splits (Geographic, v1.0)

| Set | Area | Purpose | GT use |
|---|---|---|---|
| DEV | JC's 3–4 verified calibration points on the Montpelier corridor | Calibration (camera height, sanity checks) | Free, point-level inspection allowed |
| VAL | Rest of the Montpelier corridor | Accept/reject decisions | Aggregate metrics + FN/FP review |
| B1 | Town 2 (OD-001) | Benchmark, audit only | Once per phase |
| B2 | Town 3 (OD-001) | Benchmark, audit only | Once per phase |
| B3 | Rural corridor (OD-001) | Benchmark, audit only | Once per phase |

- DEV points are excluded from VAL metrics (buffer of `evaluation.match_radius_m` around them).
- Benchmark imagery is not downloaded until the run that uses it, so no one browses it while tuning.
- Benchmark results go to `experiments/benchmark_audit.jsonl` only.

## Ground Truth Isolation

The system must never see the answer key.

- GT files live in `$FTFLLP_GT_DIR`, outside the repo, and are gitignored even if moved.
- Only `src/evaluation/ground_truth.py` may read `FTFLLP_GT_DIR`.
- `tests/test_isolation.py` must assert:
  - no file under `src/` except `src/evaluation/` contains the string `FTFLLP_GT_DIR` or imports `src.evaluation.ground_truth`
  - `src/evaluation/` does not write anything back into the pipeline tables except `eval_*` tables
  - configs contain no coordinates other than corridor references by file path
  - the hash of the GT file read at evaluation time equals the registered hash
- Evaluation outputs saved to `experiments/` contain metrics, IDs, and distances, not the GT coordinates themselves. Per-point FN/FP review notes reference GT point IDs only.
- Claude Code must never print GT contents to the console or include them in any message.
- Tuning on VAL aggregate metrics is the same accepted trade-off as FTFLFD's validation set. Point-level tuning against VAL is a protocol deviation.

## Evaluation (summary — full spec in docs/technical/02_evaluation_protocol.md)

- One-to-one matching between predicted assets and GT points (Hungarian assignment), match radius in `config/evaluation.yaml`.
- Report separately, every run:
  - **Luminaire stage (primary):** recall, precision, F1 on `has_luminaire = true`
  - **Pole stage:** recall, precision, only if GT includes non-lit poles (OD-002)
  - **Localization:** median, P90, max error (meters) on matched pairs
  - Counts: TP, FP, FN, GT total, predicted total, images used, API calls used
- Every FN reviewed individually by JC from the FN review pack (imagery available? date mismatch? occluded? detected but mislocated? detected as pole but not luminaire?). Claude Code does not open the pack.
- VAL recall reported with and without `source = gsv_visual` GT points (OD-008).
- FPs reviewed in aggregate by category (non-light pole, sign, tree, building light, duplicate).

## Kill Switch

- Max 20 iterations per phase. Tonight's session cap: 5 iterations (see docs/technical/03_tonight_runbook.md).
- Hard stop if luminaire recall on VAL < 0.50 at any accepted iteration from iter_002 on. iter_001 is a reference and exempt; if no iteration reaches 0.50 by iter_005, full stop (OD-009).
- Hard stop if median localization error on VAL > 15 m after geolocation iterations are exhausted.
- Iterations 1–5 must improve VAL luminaire recall by ≥ 3 pp, or localization median by ≥ 1 m when the change targets localization. 3 consecutive misses → full stop and root cause.
- Final go/no-go is JC's visual review of the final VAL and benchmark results, recorded in `experiments/iteration_log.md`.

## Autonomous Server Run

Phase 1 runs solo on the server: Claude Code builds the code, installs what is missing, runs the iterations, and pushes to the private GitHub repo. JC monitors remotely and audits afterwards; anything wrong is re-run, and the re-run is logged.

- **Setup:** inspect the machine and assess. Install what is missing (Python 3.11, CUDA torch, PostGIS, git). Print env vars as set/unset only.
- **Decisions are mechanical.** Accept/reject strictly by the kill switch and constraints; never override a rule. Log each one in `iteration_log.md` as `AGENT-DECIDED, pending JC review`.
- **Order is fixed.** Iterations 002–005 follow the runbook table. The agent does not invent or reorder changes; JC's audit may reorder later ones.
- **Unclear → ask JC remotely and wait** on that item. Do not guess.
- **Hard stops (no judgment):** 9,000 image cap, 5-iteration session cap, 3 consecutive misses, recall floor (OD-009), or anything that would touch GT outside `src/evaluation/`.
- **No GT registered → stop after iter_001 detection + geolocation + QA map.** No evaluation without registered GT hashes.
- **FN review is JC's** (see `02_evaluation_protocol.md` §5). The agent writes the review pack and does not open it.
- **Git:** `git init` on arrival, commit after each iteration, push to the private GitHub repo. Repo stays private until OD-006 is decided.

## Success Tiers (Phase 1, VAL and benchmarks)

| Tier | Luminaire recall | Precision | Median error | P90 error |
|---|---|---|---|---|
| Proven | ≥ 0.80 | ≥ 0.70 | ≤ 5 m | ≤ 10 m |
| Promising | ≥ 0.65 | ≥ 0.50 | ≤ 8 m | ≤ 15 m |
| Not viable | below Promising on VAL or any benchmark | | | |

Benchmark gap warning: VAL recall − benchmark recall > 0.10.

## Model Progression

1. **Level 1 — zero-shot, two-stage:** OWLv2 for poles, then OWLv2 on the upper crop for the luminaire yes/no.
2. **Level 2 — stronger zero-shot:** Grounding DINO for detection, SAM 2 to locate the pole base pixel precisely.
3. **Level 3 — fine-tuned detector:** only on labels from this project's own GIS audit loop, never on GT.
4. **Depth:** monocular metric depth as a geolocation iteration, Phase 2, Montpelier first.

Advancement requires: at least 3 threshold/parameter variations tried at the current level, plateau (< 1 pp recall gain over last 3 accepted iterations), and a written exhaustion rationale in `experiments/iteration_log.md`.

## Licensing Rules

- Repo license: Apache 2.0.
- Allowed weights/libraries: Apache 2.0, MIT, BSD. Record license + model revision in `config_snapshot.yaml`.
- Not allowed in the pipeline without a written decision in `docs/technical/open_decisions.md`: AGPL (e.g., Ultralytics YOLO), non-commercial (CC-BY-NC, e.g., Mapillary Vistas-trained weights, some Depth Anything V2 sizes), and unknown licenses.
- GSV imagery and anything derived from it is governed by Google Maps Platform Terms. See `docs/policy/01_licensing_and_terms.md`. The repo ships code and methodology, never imagery or GSV-derived asset data.
- Local image storage is a risk JC accepted for this POC only (OD-007). Images are deleted at the end of Phase 1.

## Data Rules

- Never commit: imagery, GT files, API keys, PostGIS dumps, GSV-derived coordinates.
- `data/raw/` and `data/processed/` gitignored. `data/raw/file_hashes.json` tracked.
- Every image row in the manifest records: pano_id, pano lat/lon, capture date, requested heading, pitch, fov, size, request timestamp, file SHA256.
- `data/public/` holds only aggregate metrics and synthetic examples.

## Experiment Logging

Every iteration writes `experiments/iter_NNN/`:
- `config_snapshot.yaml` — iter_id, date, change, all config versions, model id + revision + license, seed, manifest hash, GT hash (hash only), git SHA, thresholds, sampling params, geolocation method, dedup params
- `metrics.json` — DEV, VAL (and benchmark if run, `audit_only: true`): luminaire recall/precision/F1, pole recall/precision if available, localization median/P90/max, counts, API calls, runtime, GPU
- `notes.md` — change, hypothesis, result, decision, FN review (individual), FP review (aggregate), observations
- `requirements_frozen.txt`
- `figures/` — error histogram, map of TP/FP/FN (IDs only, no GT coordinates in committed figures; maps go to `data/processed/`, gitignored)

Plus: a row in `experiments/registry.csv` and an entry in `experiments/iteration_log.md`.

## What Claude Code Must NEVER Do

- Never read, print, copy, or reference GT files outside `src/evaluation/`
- Never tune anything using benchmark results, or download benchmark imagery before the benchmark run
- Never change two variables in one iteration
- Never infer or draw the corridor; use JC's exported GeoJSON
- Never commit imagery, keys, GT, or GSV-derived coordinates
- Never add a dependency or model without checking and logging its license
- Never exceed the API budget in `config/sampling.yaml` without stopping and asking
- Never request the same pano/heading/pitch/fov twice; cache by key
- Never advance a model level without the written exhaustion rationale
- Never let enrichment (LRS/TomTom) change evaluated coordinates

## What Claude Code Should Always Do

- Read this file and `docs/technical/03_tonight_runbook.md` at session start
- Read the relevant `config/*.yaml` before writing pipeline code
- Run `pytest tests/test_isolation.py` before every evaluation
- Use the GSV metadata endpoint (free) before any image request
- Log API call counts per run
- Write the FN review pack for every evaluated iteration (JC reviews it)
- Commit after each iteration with a message stating the single change and the decision, then push
- Ask JC before acting on anything ambiguous

## Project Structure

- config/            — sampling, detection, geolocation, evaluation (locked); frozen/ for benchmark configs
- data/raw/          — corridors (GeoJSON from JC), images + manifest (gitignored), file_hashes.json (tracked)
- data/processed/    — QA maps, intermediates (gitignored)
- data/public/       — aggregate, non-sensitive outputs only
- db/                — PostGIS schema
- docs/technical/    — design, evaluation protocol, runbook, open decisions, deviations
- docs/policy/       — licensing and terms
- experiments/       — registry.csv, iteration_log.md, benchmark_audit.jsonl, iter_NNN/, _template/
- notebooks/         — exploration only, never imported by src/
- src/imagery/       — the only module that talks to GSV (swappable source, OD-003)
- src/sampling/      — corridor interpolation, metadata, pano dedup, road bearing
- src/detection/     — Stage 1 poles, Stage 2 luminaires
- src/geolocation/   — camera model, ground-plane range, triangulation
- src/dedup/         — DBSCAN asset consolidation
- src/storage/       — PostGIS IO
- src/enrichment/    — LRS / TomTom snapping (post-evaluation)
- src/evaluation/    — the only module allowed to read ground truth
- src/tracking/      — experiment logging
- src/utils/         — hashing, IO
- tests/             — test_isolation.py (blocker), test_geometry.py, test_matching.py, test_dedup.py, test_cache.py

Required tests beyond isolation:
- `test_geometry.py`: synthetic camera and pole with known position; ground-plane and triangulation recover it within 0.1 m
- `test_matching.py`: Hungarian matching on synthetic points, including radius edge cases and duplicates
- `test_dedup.py`: two observations 3 m apart merge at eps 5; two poles 30 m apart stay separate
- `test_cache.py`: the same image key is never requested twice

## Key Documents

- `docs/technical/01_project_design.md` — pipeline and geometry
- `docs/technical/02_evaluation_protocol.md` — matching and metrics
- `docs/technical/03_tonight_runbook.md` — step-by-step for tonight
- `docs/technical/open_decisions.md` — unresolved decisions
- `docs/technical/protocol_deviations.md` — append-only deviations log
- `docs/policy/01_licensing_and_terms.md` — licenses and GSV terms
- `db/schema.sql` — PostGIS schema, including the GIS audit table
