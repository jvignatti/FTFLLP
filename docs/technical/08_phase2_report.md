# 08 — Refinement Phase 2 Report (target 0.90 / 0.90)

**Document:** `docs/technical/08_phase2_report.md`
**Date:** 2026-11-07
**Decided by:** JC (OD-019): re-aim the zoom images, keep refining to 0.90, let Codex propose improvements and data sources.
**Status:** phase 2 **stopped** at the 3-consecutive-miss rule after ref_008. **No phase-2 change was accepted. Target not met.**
**Decisions:** AGENT-DECIDED under the protocol, pending JC review.

## 1. Result

The best state is still **ref_002** (phase 1). The pipeline output was verified identical to the state scored on EXAM in `83a5a5f`, so the EXAM result stands and EXAM was not read again (PD-004 below).

| Set | Precision | Recall | F1 | Target |
|---|---|---|---|---|
| DECIDE | 0.54 [0.36–0.70] | 0.88 [0.66–0.97] | 0.67 | 0.90 / 0.90 |
| EXAM | 0.41 [0.25–0.59] | 0.65 [0.41–0.83] | 0.50 | 0.90 / 0.90 |

## 2. What phase 2 tried (all committed and audited)

| Iteration | Author | Single change | DEV (Codex labels) | DECIDE (JC labels) | Decision |
|---|---|---|---|---|---|
| advise_001 | Codex | 15 proposals (methods, imagery, models, data sources) | — | — | triaged (`experiments/advise_001/review.md`) |
| zoomaim | orchestrator | 437 re-aimed zoom images downloaded (437 of 2,000 requests) | — | — | data stage |
| ref_006 | orchestrator (JC-directed) | Zoom aim from each pole's pixel azimuth | F1 0.36 → **0.44** | F1 0.67 → 0.59 (recall −0.18) | MISS |
| ref_007 | Codex (its proposal P06) | OWLv2-large as zoom fixture scorer | F1 0.36 → **0.43** | F1 0.67 → **0.68**, FP 13 → 10, but 1 light lost (recall −0.059) | MISS (recall veto) |
| ref_008 | Codex | 4 fusion / verification rules tried, none improved DEV | no gain | — | NONE = MISS → **STOP** |

Every iteration has `[task] [change] [guard] [run] [decision] [audit]` commits, its `ref/NNN` branch on GitHub, and a PASS audit by an independent subagent.

## 3. Findings

1. **DEV and DECIDE disagree, systematically.** In ref_004, ref_006 and ref_007, Codex's own labels said the change helped while JC's DECIDE poles said it hurt or vetoed it. Two causes, both measurable:
   - **Exam bias.** JC's labels come from predicted-lit lists, so recovering lights the pipeline missed (what DEV rewards) is invisible on DECIDE, while any extra false light shows.
   - **Weak DEV.** DEV has 12 AI-labelled lights; the labeler agrees with JC 90%.

   Together these mean **the loop cannot reliably find improvements**: Codex optimizes a signal that the decision set does not share.
2. **The recall guard is a hard veto at this sample size.** With 17 DECIDE lights, losing one light is a recall drop of 0.059, three times the 0.02 limit. ref_007 cut false lights from 13 to 10 and raised F1, but lost one light and was rejected. That is the rule working as written, and it is a rule JC may want to restate (pre-declared, not retroactive).
3. **OWLv2-large is the most promising lever seen so far.** It was the only change to raise DECIDE F1 and precision. It failed only the one-light veto.
4. **Re-aiming alone did not help on DECIDE**, even though DEV recall rose sharply (0.50 → 0.75). Its value can only be judged on an unbiased exam (finding 1).

## 4. Why 0.90 is out of reach in this setup

The pipeline is not the only limit; the measuring instrument is too.
- An exam of 17 lights per side cannot certify 0.90: zero errors on 17 proves only ≥ 0.80.
- An exam drawn from predicted-lit poles cannot reward recall.
- A DEV signal that disagrees with the exam cannot steer the search.

More iterations of the same loop would mostly spend iterations.

## 5. Decisions for JC (from Codex's proposals and the audits)

| # | Decision | Recommendation |
|---|---|---|
| 1 | **P02: independent, prediction-blind exam:** JC labels ~150 poles drawn from all predicted poles (zoom images make it quick) | **Do this first.** It fixes findings 1 and 2 and makes 0.90 measurable |
| 2 | **Recall guard:** restate as "lose no more than 1 light per iteration" or use an interval-based rule (pre-declared for phase 3) | Restate together with the new exam |
| 3 | **Re-test with the new exam:** OWLv2-large zoom scorer (ref_007) and re-aimed zoom (ref_006) | Run both as phase 3 iterations |
| 4 | **P08: utility / municipal lighting records** (GMP streetlight billing, Montpelier Public Works) | Request them; positive records are strong evidence |
| 5 | **P12: fine-tuning** on AI labels (OD-017) | Only after the new exam exists and zero-shot plateaus on it |
| 6 | **P13–P15: lighting-evidence database, OSM, rights-cleared imagery** | Later; P15 also removes the Google-terms risk (OD-015) |
| 7 | **PD-003 / PD-004 ratification** | See protocol_deviations.md |

## 6. PD-004 disposition

PD-004 pre-declared a second EXAM look at the end of phase 2. Because no phase-2 change was accepted, the orchestrator verified that the current pipeline output is **identical** to the state already scored (303 poles, 75 lit, same positions and calls) and **did not read EXAM again**. This keeps EXAM's single look intact.
