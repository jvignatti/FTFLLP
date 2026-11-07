# ref_002 — independent audit (Claude subagent, fresh context)

VERDICT: PASS

1. ONE CHANGE: PASS. One line changed: `config/sampling.yaml` zoom.threshold null → 0.15. Matches change.json.
2. SCOPE: PASS. `git show --stat ref/002` (fbdc895) touches only `config/sampling.yaml`; forbidden_files = [].
3. ISOLATION: PASS. codex_task.md shows only DEV numbers. Protected refs carry a documented false-positive override, plausible because the protocol text Codex was told to read contained the location before e2dc1e7.
4. LICENCE: PASS. No dependency or model added.
5. DECISION: PASS. Recomputed vs ref_001: F1 +0.0145 (≥ 0.01), recall drop 0.0000, GMP coverage drop 0.000. ACCEPT is correct.
6. STATE: PASS. iterations_used 1, consecutive_misses 0, stop null; the void attempt is not counted.
7. TRACE: PASS. Stage commits 41a174e [task], fbdc895 + a06cfa5 [change], 5334da4 + b2aa8d1 [guard], 43bb573 [run], c25ea75 [decision]; merge 837d1b1 (parents 43bb573 + fbdc895).

## Auditor notes and orchestrator responses

| Note | Response |
|---|---|
| (a) The false-positive override was added to the harness mid-iteration, after the automatic guard failed | Logged as **PD-003**, pending JC ratification |
| (b) Codex saw the exam location through the protocol text (orchestrator's fault). The location is also readable in `src/evaluation/holdout.py`, which Codex can open | Stated plainly in PD-003. Exam isolation is **detection, not prevention**: every Codex command and output is scanned for protected references, and any access voids the iteration. Event log for this iteration: sha256 recorded in change.json |
| (c) The gain is one DECIDE false positive (14 → 13), well inside the Wilson intervals | Agreed; the rule (≥ 0.01 F1) was met. The final report shows intervals for every step |
| (d) Codex's in-sandbox test count (48 passed / 8 setup errors, temp-dir permissions) differs from the guard's (56 passed) | The guard's out-of-sandbox run is authoritative; noted |
| (e) Missing records: change.md, registry row, iteration_log entry | The protocol now names change.json as the change record. The harness writes the registry row and iteration_log entry; ref_002 backfilled |
| (f) Correction 004c8fb after the decision commit | The correction is documented; the decision is unaffected |
