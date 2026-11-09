# FTFLLP

Open-source proof of concept: build a streetlight (alumbrado público) inventory from street-level imagery, then hand it to GIS engineers to audit instead of collecting it by hand.

## Objective

Detect every pole along a road, decide which ones carry a street-lighting fixture, place each one on the map within a few meters, and store it in PostGIS with a full audit trail. Prove it on one corridor in Montpelier, Vermont, then retest it unchanged in other towns and a rural area.

## Current Status (2026-11-08)

- **Phase:** 1 — proof of concept, closed for audit. Repository made public by the owner (OD-006).
- **Corridors:** Montpelier Berlin St + River St (2.8 km, tuned); Barre St, Montpelier (exploration); Barre City S Main St (benchmark B1, frozen config).
- **Imagery:** Google Street View Static API, POC only (`docs/policy/01_licensing_and_terms.md`). Images, labels and GSV-derived coordinates are **not** in this repository.
- **Models:** OWLv2 (Apache-2.0) zero-shot. In the refinement phase Codex (OpenAI) labelled and tuned under Claude Code's methodology guard (OD-015).
- **Hardware:** single RTX 3090.

### Results, scored against the owner's blind labels

| What | Result |
|---|---|
| Pole positions from the GMP utility database (georeference) | correct on 89/89 Montpelier poles (owner's check) |
| Light call by AI visual review, one picture per known pole | **98% agreement** (47/48, 95% CI 89–99.6%) |
| Light call by the automatic pipeline, best state ref_002, per known pole | **66% agreement** (57/86, 95% CI 56–75%); recall 0.83, precision 0.37 |
| Automatic pole finding vs GMP poles | 83% within 10 m (tuned corridor); 83–85% on untuned streets |

**Conclusion:**
- Poles can be placed from existing utility data.
- Whether a known pole carries a light can be decided reliably from a single street-level picture of it.
- The automatic detector still points its box at the wrong object too often (branches, signs, neighbouring poles); this is the main open problem.

Full narrative: `docs/technical/07_final_report.md` (phase 1), `08_phase2_report.md` (phase 2), OD-021 in `docs/technical/open_decisions.md` (GMP-pole approach). How to audit: [`AUDIT.md`](AUDIT.md).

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
