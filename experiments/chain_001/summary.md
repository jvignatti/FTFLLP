# chain_001 — provisional overnight chain

**Status: interrupted twice during S3.** Cause: Stage 2 sent every crop of an image through the OWLv2 processor at once (~0.65 GB RAM per crop, +12 GB on an 18-pole image). Fixed by processing 4 crops at a time (peak +0.6 GB, scores unchanged within 9e-6). S3–S8 not run yet. Resumable: `python -m src.cli chain` continues at S3 with the same frozen labels.

One change per step, built on the last accepted step. Decided mechanically on **proxy** metrics fixed in `config/overnight_chain.yaml` before the run. **Not official iterations:** they re-run with ground truth and the CLAUDE.md kill switch when GT exists. Decisions: AGENT-DECIDED, pending JC review.

Labels: {'no_light': 44, 'light': 28, 'not_pole': 25} reviewed poles from `explore_001/C5_gmp_verifier` (AUDIT set, OD-014 b assumed).

| Step | Change | Decision | Light precision | Light recall (of JC-accepted) | Proxy F1 | Lit | Assets | GMP coverage | GMP median m | Assets / GMP pole |
|---|---|---|---|---|---|---|---|---|---|---|
| S0_baseline | `iter_001 config` | baseline | 0.301 | 1.0 (28/28) | 0.463 | 118 | 328 | 0.838 | 4.04 | 3.31 |
| S1_distractors | `detection.level_1.stage_2_luminaire.distractor_queries = ['utility pole crossarm', 'electrical transformer', 'power line insulator', 'top of a wooden utility pole']` | **ACCEPT** | 0.368 | 0.929 (26/28) | 0.528 | 89 | 328 | 0.838 | 4.04 | 3.31 |
| S2_crop_height | `detection.level_1.stage_2_luminaire.crop.width_rule = 0.6x_bbox_height` | **ACCEPT** | 0.408 | 0.964 (27/28) | 0.574 | 100 | 328 | 0.838 | 4.04 | 3.31 |

## Reasons

- **S1_distractors** (JC 2026-11-04 (iter_002)): proxy F1 0.463 -> 0.528 (+0.065, need >= 0.03)
- **S2_crop_height** (JC 2026-11-04 (iter_003, OD-011 b)): proxy F1 0.528 -> 0.574 (+0.046, need >= 0.03)

## Accepted changes (final provisional config)

- `detection.level_1.stage_2_luminaire.distractor_queries = ['utility pole crossarm', 'electrical transformer', 'power line insulator', 'top of a wooden utility pole']`
- `detection.level_1.stage_2_luminaire.crop.width_rule = 0.6x_bbox_height`

## Limits of the proxy

- Light recall only counts the 27 lights JC accepted among poles C5 called lit. Lights on poles never called lit are invisible to it; review `lit_unlabelled` assets in the review tool.
- GMP agreement says nothing about city-owned standards (not in GMP).
- After the GMP verifier, GMP median distance is ~0 by construction and is not a localization measure.
