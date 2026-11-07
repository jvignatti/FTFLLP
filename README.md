# FTFLLP

Open-source proof of concept: build a streetlight (alumbrado público) inventory from street-level imagery, then hand it to GIS engineers to audit instead of collecting it by hand.

## Objective

Detect every pole along a road, decide which ones carry a street-lighting fixture, place each one on the map within a few meters, and store it in PostGIS with a full audit trail. Prove it on one corridor in Montpelier, Vermont, then retest it unchanged in other towns and a rural area.

## Current Status

- **Phase:** 1 — proof of concept
- **Pilot corridor:** Berlin Street to US-2 / River Street, Montpelier (~3 mi)
- **Imagery:** Google Street View Static API (POC only; see `docs/policy/01_licensing_and_terms.md`)
- **Models:** open-source detection (OWLv2, Apache-2.0). From the AI refinement phase on, Codex (OpenAI) labels images and tunes the pipeline under Claude Code's methodology guard (OD-015)
- **Hardware:** single RTX 3090 server

## How It Works

1. Sample the corridor every 10 m; get panoramas from the free metadata endpoint; dedupe.
2. Pull four road-relative views per panorama.
3. Detect poles, then check each pole for a luminaire.
4. Turn pixels into coordinates with camera geometry (ground-plane range, then multi-view triangulation).
5. Merge repeated sightings into one asset per pole.
6. Score against ground truth that the pipeline never sees.
7. Snap to the VTrans LRS for reference.

## Methodology

Same discipline as [FTFLFD](https://github.com/jvignatti/FTFLFD):

- One change per iteration
- Geographic splits; frozen benchmark towns, run once per phase
- Ground truth isolated from the pipeline by code and by test
- Recall-first, with a precision floor and localization limits
- Every run reproducible from hashes, config versions, model revisions and seed
- Every failure logged

See `CLAUDE.md` for the full specification and `docs/technical/03_tonight_runbook.md` for the first session.

## Data Policy

- No imagery, ground truth, keys, or GSV-derived coordinates are committed.
- Only hashes, configs, aggregate metrics, and logs are tracked.

## Limitations, stated openly

This is a small-sample proof of concept, not a production system. It used Google Street View on a few corridors to see whether the method works. To iterate within budget, it kept images locally, which Google's terms restrict; that risk was accepted for the POC only, and the images are deleted at the end of Phase 1. A real implementation would need an agreement with Google or a different imagery source. In the refinement phase, image content was also sent to OpenAI (Codex) for labeling and tuning, a risk the project owner accepted for the POC (OD-015). See `docs/policy/01_licensing_and_terms.md`.

No open streetlight data exists for Montpelier, so the ground truth was built by hand from mixed sources. Each point records its source, and points confirmed only from Street View are reported separately (OD-008).

## Environment

- Python 3.11, `pip install -r requirements.txt`
- PostGIS, connection via `FTFLLP_PG_DSN`
- `GOOGLE_MAPS_API_KEY`, `FTFLLP_GT_DIR` (outside repo), optional `TOMTOM_API_KEY`

## License

Apache 2.0

## Running (session 1)

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/Scripts/python.exe torch torchvision --index-url https://download.pytorch.org/whl/cu124
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m pytest                       # all 5 test files; isolation must pass

python -m src.cli env-check          # Step 0 -> experiments/iter_000/env.txt
python -m src.cli db-init            # apply db/schema.sql to $FTFLLP_PG_DSN
python -m src.cli register-corridor  # after JC exports data/raw/corridors/montpelier_main.geojson
python -m src.cli register-gt        # hashes GT files in the GT dir (never parsed)
python -m src.cli plan-manifest      # free metadata calls; prints planned requests + cost
python -m src.cli download           # <= 2,500 requests pre-approved, else --approved-by-jc
python -m src.cli run-session --push # iter_001..iter_005 in fixed order, commit after each
```

Iteration changes are fixed in `config/iteration_plan.yaml`; accepted changes accumulate in
`config/accepted_overrides.yaml` on top of the base configs. Orchestration lives in `src/pipeline/`
and `src/cli.py`.
