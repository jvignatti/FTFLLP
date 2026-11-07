# 07 — Phase 1 Final Report: Streetlight Inventory from Street-Level Imagery

**Document:** `docs/technical/07_final_report.md`
**Date:** 2026-11-06
**Corridor:** Montpelier, VT: Berlin St + River St (2.8 km, VAL) and Barre St (0.9 km, exploration)
**Status:** refinement loop **stopped** at the 3-consecutive-miss rule (OD-018). The 98% target (OD-016) was **not met**.
**Decisions in this document:** AGENT-DECIDED under the protocol, pending JC review.

---

## 1. Result in one table

Light call = does a detected pole carry a street light. Scored against JC's own labels, which were never used for tuning (OD-016). Wilson 95% intervals in brackets.

| Set | Lights | Precision | Recall | F1 |
|---|---|---|---|---|
| DECIDE (used for iteration decisions) | 17 | 0.54 [0.36–0.70] | 0.88 [0.66–0.97] | 0.67 |
| **EXAM (scored once, after the loop stopped)** | 17 | **0.41 [0.25–0.59]** | **0.65 [0.41–0.83]** | **0.50** |
| All 127 human-labelled poles | 34 | 0.47 [0.35–0.60] | 0.76 [0.60–0.88] | 0.58 |
| Target (OD-016) | | 0.98 | 0.98 | |

| Pole finding (vs GMP utility poles, a pipeline prior and not GT) | Berlin + River | Barre St (never tuned on) |
|---|---|---|
| GMP poles with a prediction within 10 m | 83% (82/99) | 85% (34/40) |
| Predicted poles per GMP pole | 3.06 | 3.38 |

**Verdict against CLAUDE.md's success tiers:**
- **Pole finding works and transfers:** 83% on the tuned corridor, 85% on an untuned street.
- **The light call is not viable yet.** Precision on JC's labels is 0.41–0.54, below the "Promising" floor of 0.50 precision on EXAM.
- **The proof of concept is therefore split:** detecting and locating poles is shown; deciding which poles are lit is not.

## 2. JC's methodology (what the project was built on)

From `CLAUDE.md` and JC's decisions during the session:

1. **One change per iteration**, every failure logged, and every decision mechanical against a rule fixed in advance.
2. **The answer key is isolated.** GT and later JC's exam labels live outside the repo and are readable only by `src/evaluation/`, enforced by tests (`tests/test_isolation.py`).
3. **Recall first**, with a precision floor. A missed light costs a field search; a false one costs a click.
4. **Boring models first:** zero-shot OWLv2 (Apache-2.0), with fine-tuning only after documented exhaustion.
5. **Full reproducibility:** manifest, corridor, priors and exam are hashed; model revisions are pinned; seeds fixed; the git SHA is recorded for every run.
6. **Human in the loop where it matters:** JC chose the corridor segments, the GMP verifier design (OD-010), the crop fix (image 939), multi-view agreement, zoom imagery, Barre St, and the AI refinement roles (OD-015–018).
7. **Every stage is committed** for GitHub audit (protocol §6).

## 3. What happened, in order (with commits)

| Stage | What | Key result | Commit |
|---|---|---|---|
| Setup | Pipeline, 5 test files, CUDA, PostGIS | 42 tests | 0284bf0, 6973d43 |
| iter_000 | 273 panoramas, 1,092 images, $0 | Manifest accepted | 548af31 |
| iter_001 | OWLv2 baseline (not scored: no GT) | 328 poles, 118 lit | ddb0d19 |
| JC review 1 | 111 poles in the review tool | Stage 2 precision 0.27 | (labels outside repo) |
| explore_001 | 6 single-change candidates vs GMP | Camera height 2.0 m implied by GMP | ac376fc |
| chain_001 | JC-approved chain S1–S8, decided on JC labels (proxy) | F1 0.46 → 0.74 (proxy) | d7e1f87 |
| S9 / Barre St | Zoom images (438) rejected (mis-aimed); Barre St run | Pole finding transfers (85%) | 6a1192d |
| Governance | AI refinement protocol, OD-015–018 | Fixed before any refinement | 3f61e80 |
| ref_001 | Exam built from JC's 127 poles (DECIDE/EXAM) | DECIDE F1 0.652 | 74bc394 |
| label_002 | Codex labelled 240 non-exam poles | 0.90 agreement with JC on DECIDE | a26fd1e |
| ref_002 | Codex: zoom light threshold null → 0.15 | **ACCEPT**, F1 0.667 | c25ea75 |
| ref_003 | Codex: zoom threshold 0.15 → 0.20 | MISS (recall −0.12) | 251cd3a |
| ref_004 | Codex: zoom threshold 0.15 → 0.10 | MISS (F1 −0.03) | f3b269d |
| ref_005 | Codex tried fusion, spatial filter, pole-score floor; none helped DEV | NONE = MISS → **STOP** | 97fcbb6 |
| EXAM | Scored once on ref_002 | F1 0.50 | 83a5a5f |

Every refinement iteration has separate `[task] [change] [guard] [run] [decision] [audit]` commits, its Codex branch `ref/NNN` on GitHub, and an independent subagent audit (`experiments/ref_NNN/audit.md`). All four audits returned PASS. One void attempt (ref_002 attempt 1, Codex sandbox could not start) is recorded and not counted.

## 4. What worked

- **Pole detection and placement.** Zero-shot OWLv2 finds about 84% of GMP poles within 10 m on both streets, with no tuning on Barre St.
- **JC's domain fixes were the biggest gains of the whole project:**
  - extending the light crop above the pole box (image 939): +0.10 F1
  - multi-view agreement: +0.08
  - distractor queries: +0.07
  - crop width from pole height: +0.05
- **The GMP verifier** merges duplicates onto known poles and flags 49 "challenge" poles that GMP lacks (likely city-owned standards).
- **The process itself:** isolation tests caught every planted leak; the guard caught real issues (a protected path in Codex's log, an encoding capture bug, a chain that looked like it made API calls); every decision is reproducible from the record.

## 5. Why the light call stalls (root causes)

1. **Resolution.** At 640 px / 90°, a fixture 15–20 m away is a few pixels. JC himself marked 9–14 poles "can't tell". Zoom images fix this when aimed right, but 30° frames aimed from map positions miss the pole often enough to lose real lights (S9).
2. **Distractors look like lights at this size.** Transformers, crossarms and pole tops score as "street light" in zero-shot OWLv2. Most false lights on JC's labels are real poles with no light (12 of 13 on DECIDE, 11 of 16 on EXAM).
3. **The exam is biased toward recall.** JC labelled poles from predicted-lit lists, so the exam cannot see lights the pipeline never called lit. Codex's DEV set did see them (10 of 12 DEV lights were missed at ref_001). Changes that recover those lights look neutral or harmful on DECIDE. This explains why DEV and DECIDE disagreed in ref_004.
4. **The AI labeler ceiling.** Codex agrees with JC on 90% of DECIDE poles. Tuning on Codex's labels cannot, on its own, push a model to 98% against JC.
5. **Small exam.** 17 lights per split: one pole moves F1 by about 0.015, and "98%" means zero mistakes on 17, which proves only ≥ 0.80. The DECIDE (0.67) vs EXAM (0.50) gap sits mostly inside the intervals.

## 6. Limitations an auditor should know

- **OD-015:** Street View image content was sent to OpenAI (Codex) for labeling and tuning; JC accepted the terms risk for the POC. Images were never committed or published and are deleted at the end of Phase 1 (OD-007).
- **PD-003:** Codex read the exam storage location once, in protocol text written by the orchestrator. No access was found in any event log. Isolation afterwards rested on detection (event-log scans and tests), not secrecy.
- **Guidance before ref_005** was written by an orchestrator who had seen DECIDE results. It contains only decisions and generic levers (audited PASS), but the influence cannot be fully excluded.
- **No GIS ground truth exists yet.** Positions are compared to GMP (a pipeline input), so localization accuracy is not established.
- **The provisional chain (S1–S8)** was decided on JC's labels before those labels became the exam. Its changes are in the reference state, so the exam is not perfectly independent of JC's first review.

## 7. Recommended next steps (in order, each a single change)

1. **Re-aim the zoom images** from each pole's pixel azimuth in its best sighting, which has no position error. About 440 requests, $0; 1,874 of 9,000 used. This is the most direct fix for root cause 1.
2. **Make the exam unbiased:** JC labels about 150 poles drawn from all predicted poles, not only predicted-lit ones (zoom images make this quick). That makes recall gains measurable and turns "98%" into a defensible number.
3. **Stronger zero-shot detector:** OWLv2-large (Apache-2.0) on the zoom frames.
4. **Fine-tune only after 1–3 plateau** (OD-017), on AI labels of non-exam poles, and only if the labeler stays ≥ 0.90 against JC.
5. **Use GMP as the pole list** (OD-010 already allows it as a prior): classify lights on known poles instead of detecting poles, which removes most non-pole false lights.
6. Benchmarks B1–B3 (OD-001) only after the light call reaches the "Promising" tier on an unbiased exam.

## 8. Reproduce

`README.md` (setup) → `python -m src.cli env-check` → corridor + manifest (`plan-manifest`, `download`) → `python -m src.pipeline.apply` / `chain` → refinement harness in `src/refine/` (protocol `06_refinement_protocol.md`). The replication skill `skills/streetlight-inventory/SKILL.md` is the short path for a new town.
