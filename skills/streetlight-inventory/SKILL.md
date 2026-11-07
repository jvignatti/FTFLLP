---
name: streetlight-inventory
description: Replicate the FTFLLP streetlight inventory (poles + which ones carry a street light) on a new town or corridor from street-level imagery, with JC's isolated-answer-key methodology. Use when extending the Montpelier proof of concept to another Vermont town, a rural road, a benchmark area, or statewide planning.
---

# Streetlight inventory: replicate on a new corridor

The Montpelier proof of concept (`docs/technical/07_final_report.md`) showed:
- **Poles:** detection and placement work and transfer: about 84% of utility poles found within 10 m, on a street never tuned on.
- **Lights:** the light call does not work yet: precision 0.41–0.54 against human labels.

Replicate the pole stage as-is. Treat the light stage as unfinished: measure it honestly and improve it with the next steps in the report (§7), one change at a time.

The method is the product: **one change per iteration, an answer key the pipeline never sees, every stage committed**. Read `CLAUDE.md` and `docs/technical/06_refinement_protocol.md` before changing anything.

## Steps

1. **Corridor.** The owner (JC or the GIS lead) selects road segments (e.g. VCGI road OBJECTIDs) or exports a polyline. You only merge, never draw. Add it to `config/sampling.yaml` with an `image_id_offset` unique across corridors, then run `python -m src.cli register-corridor --corridor <name>`.
   *Done when* the corridor hash is in `data/raw/file_hashes.json` and the merge is logged as a protocol deviation if the owner did not export it.
2. **Decide what the area is before seeing any imagery:** VAL (tuning allowed on aggregates), EXPLORATION (observed only), or BENCHMARK (run once with a frozen config; `config/frozen/`). A benchmark's imagery is not downloaded before its run.
   *Done when* the decision is written in `docs/technical/open_decisions.md`.
3. **Imagery.** Run `python -m src.cli plan-manifest --corridor <name>` (free metadata). Check planned requests against the budget, get the owner's approval above 2,500, then run `download --corridor <name>`.
   *Done when* the manifest hash is registered and 10 random images pass the framing check (`experiments/iter_000/notes.md` shows the format).
4. **Priors.** Fetch GMP poles and lines within 30 m: `src.priors.gmp.fetch(line, 30, corridor)`. GMP is a pipeline prior and verifier (OD-010). It can never be the answer key.
   *Done when* the priors are hashed under `priors`.
5. **Run the frozen config unchanged:** `src.pipeline.apply.run_corridor("chain_001", corridor)` plus the accepted `config/accepted_overrides.yaml`.
   *Done when* the run is in the review tool (`python -m src.cli review`) and its GMP coverage is recorded.
6. **Answer key.** The owner labels poles in the review tool, light / no light / not a pole / can't tell, using the zoom image first. Draw labels from **all** predicted poles, not only predicted-lit ones (the Montpelier exam was biased; report §5.3). Aim for ≥ 150 poles so the 95% intervals mean something. Labels move outside the repo through `src/evaluation/holdout.py` (DECIDE / EXAM blocks).
   *Done when* the isolation tests pass and no human label file is inside the repo (`tests/test_isolation.py`).
7. **Measure.** Score DECIDE with `src.evaluation.run.holdout_score`. Score EXAM **once**, at the end. Always report Wilson intervals and the GMP pole coverage beside the light metrics.
   *Done when* the metrics are committed as their own stage.
8. **Improve (only if this is a VAL area):** run the refinement loop in `src/refine/`: Codex proposes one change on DEV (AI labels), Claude guards and decides on DECIDE, and a subagent audits each iteration. Stop at the caps in OD-018.
   *Done when* each iteration has `[task] [change] [guard] [run] [decision] [audit]` commits and a PASS audit.

## Lessons from Montpelier phases 1-2 (read before step 8)

- The exam must be prediction-blind (step 6). An exam drawn from predicted-lit poles rewards precision but not recall, and AI-labelled DEV sets then disagree with it. Phase 2 lost its whole budget to that disagreement (`docs/technical/08_phase2_report.md`).
- Size the exam to the target: ≥ 150 poles. With ~17 lights a recall guard of 0.02 becomes "lose no light", and "0.90" cannot be certified.
- Best lever seen: OWLv2-large as the zoom fixture scorer (more true lights, fewer false lights). Re-test it first on an unbiased exam.
- Biggest gains came from the domain owner's eye: crop above the pole box, multi-view agreement, distractor queries. Keep the review tool in the loop.

## Hard rules

- Only `src/evaluation/` reads GT or exam labels. The exam location appears in no document an agent reads.
- One change per iteration. Rejected changes stay on their `ref/NNN` branch, unmerged.
- Apache-2.0 / MIT / BSD models and code only. Record licence + revision in the config snapshot.
- Never commit imagery, keys, labels or GSV-derived coordinates. Keys go in `.env` (template `.env.example`). Use GitHub noreply authorship.
- Windows + Codex: use `-c windows.sandbox="unelevated"`. Sandboxed runs write to a worktree-local `data/processed_local/` and read shared caches (`src/utils/io.py`).
