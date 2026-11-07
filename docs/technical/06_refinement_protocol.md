# 06 — AI Refinement Protocol (Phase 1, after JC's hand review)

**Document:** `docs/technical/06_refinement_protocol.md`
**Version:** 1.0 — fixed 2026-11-06, before any refinement iteration ran
**Decided by:** JC (2026-11-06), answers recorded in OD-015 … OD-018
**Purpose:** say who does what, what counts as success, and how every step can be audited.

## 1. Roles

| Role | Who | Does | Never does |
|---|---|---|---|
| Human truth | JC | Labeled 127 poles in the review tool (two rounds). No further labeling is planned. | — |
| Orchestrator and methodology guard | Claude Code | Writes each Codex task, reviews every Codex change against this protocol, runs the evaluation, applies the decision rule, logs and commits | Judges images itself (no double labeling) or tunes on the exam |
| Labeler and tuner | Codex (OpenAI, `codex exec`) | Labels non-exam poles from images; proposes and implements exactly one change per iteration in an isolated worktree | Sees exam labels, exam-pole images in training, or the exam storage path |
| Auditor | Claude subagent (fresh context) | Independently checks each iteration record against this protocol and returns PASS / FLAG | Changes code or data |

JC accepted that Codex sees Street View imagery (OD-015). Images are never committed or published.

## 2. Data and splits

- **Human labels (exam material):** 127 physical poles on Berlin St / River St, merged across JC's two rounds. Where JC disagreed with himself (4 poles), the later decision wins. Labels: light / no_light / not_pole / unsure (unsure is excluded from scoring).
- **Split:** the corridor is cut into 200 m blocks along the line. Blocks are assigned to **DECIDE** or **EXAM** with a fixed seed so each side gets about half the lights. DECIDE scores every iteration. EXAM is scored once, when DECIDE reaches the target or the loop stops.
- **Storage:** a location outside the repo that only `src/evaluation/holdout.py` knows, SHA256 registered. Enforced by `tests/test_isolation.py`. Its path and name are deliberately not written in any document an agent reads.
- **AI labels:** Codex labels every predicted pole that is not an exam pole (within 3 m of one, or sharing a sighting with one). Codex also labels the DECIDE poles blind, only to measure how well it agrees with JC. Those labels are never used for training.
- **Barre St** stays exploration: observed, never tuned on, never trained on.

## 3. Target and metrics

- **Target (OD-016):** light-call **precision ≥ 0.98 and recall ≥ 0.98** on DECIDE, then confirmed on EXAM. Reported with Wilson 95% intervals.
- Precision = labelled-light poles called lit / labelled poles called lit. Recall = labelled-light poles called lit / labelled-light poles. A labelled light with no matching prediction counts as missed.
- **Known bias, always reported:** JC labelled poles from predicted-lit lists. Recall is therefore measured only over lights the pipeline detected at least once.
- Pole finding and positions are still reported against GMP (OD-010), as diagnostics.

## 4. Iteration loop (≤ 19 more, OD-018)

Iterations are numbered `ref_002 … ref_020` (iter_001 is the reference). Each one:

1. **Task:** Claude writes the Codex task with the current state, the dev metrics (on AI labels, never DECIDE/EXAM labels) and the rules. It is saved as `experiments/ref_NNN/codex_task.md`.
2. **Change:** Codex works in a git worktree and makes **one** change (code or config), described in `change.json` (structured record Codex returns). Its full event log is saved (`codex_events.jsonl`, local only).
3. **Guard:** Claude checks:
   - the diff changes one thing
   - no access to the holdout path, in either the event log or the code
   - licences are Apache/MIT/BSD
   - no exam data used
   - tests pass

   A failure means REJECTED_PROTOCOL; it counts as a miss and nothing is merged.
4. **Run and score:** Claude runs the pipeline and scores DECIDE.
5. **Decide (mechanical):** ACCEPT if DECIDE light F1 improves by ≥ 0.01, recall drops by ≤ 0.02, and GMP pole coverage drops by ≤ 0.02. Otherwise MISS.
6. **Audit:** a subagent checks the record and returns PASS or FLAG. A FLAG blocks the merge until Claude resolves it in writing.
7. **Record:** commit and push with the decision. Registry row, iteration log entry.

**Stops (any one):**
- DECIDE ≥ 0.98 / 0.98 → score EXAM once → report
- 20 phase iterations
- 3 consecutive MISS / REJECTED
- 2,000 more Street View requests
- any hard rule from CLAUDE.md

## 5. Training (OD-017)

- Allowed after zero-shot plateaus: no ≥ 0.01 F1 gain in 3 consecutive zero-shot iterations. An exhaustion note is written to `iteration_log.md` first.
- Training data: AI labels on non-exam poles, used only if Codex agrees with JC on the DECIDE poles at ≥ 0.90 light/no-light accuracy. JC labels are never training data: they are the exam.
- Only Apache-2.0 / MIT / BSD weights and code. Model id, revision, licence and training-data hash are logged.

## 6. Commits per stage (JC, 2026-11-06: "every stage has to have commits and traceability")

Every stage is its own commit, pushed right away, so GitHub history alone reconstructs the run:

| Stage | Commit message prefix | Contains |
|---|---|---|
| Task | `ref_NNN [task]` | `codex_task.md` (exact prompt sent to Codex), its SHA256 |
| Change | `ref_NNN [change]` | Codex's diff in the code (on branch `ref/NNN`), `change.json`, Codex session id, event-log hash |
| Guard | `ref_NNN [guard]` | `guard.json`: each check with pass/fail |
| Run | `ref_NNN [run]` | `metrics.json`, config snapshot, runtime, API calls |
| Decision | `ref_NNN [decision]` | `decision.md`; ACCEPT merges `ref/NNN` into `main`, MISS leaves it unmerged |
| Audit | `ref_NNN [audit]` | `audit.md`: the subagent's PASS / FLAG with reasons |

Labeling batches commit the same way (`label_NNN [task|result|guard]`): prompt, schema, Codex session id, label counts, file hashes. The labels themselves stay local. Every commit message ends with the stage outcome. Local-only files (images, event logs, labels) are referenced by SHA256 in the committed records, so an auditor can verify them against the machine.

## 7. Audit trail per iteration

`experiments/ref_NNN/`: `codex_task.md`, `task.json`, `change.json` (Codex's structured change record), `diff.patch`, `guard.json`, `metrics.json` (DECIDE only, plus EXAM when scored), `decision.md`, `audit.md`. Local only: Codex event log, AI-label files, images.

## 8. Final deliverables

1. `docs/technical/07_final_report.md`: JC's methodology, every decision, the metrics trajectory, and the EXAM result with intervals.
2. A replication skill (`skills/streetlight-inventory/`) for the next engineer to run this on another town quickly.
