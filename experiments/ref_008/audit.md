# ref_008 and phase-2 STOP — independent audit (Claude subagent, fresh context)

VERDICT: FLAG (one item) → **resolved**, see below

1. NO CHANGE CLAIM: PASS. change.json NONE, diff 0 bytes; `git log main..ref/008` is empty.
2. ISOLATION: PASS. DEV numbers and decisions only; no protected references.
3. RULE 7: PASS. NONE is counted as a miss (protocol :47, :56).
4. STATE/STOP: **FLAG.** The numeric fields are correct (phase 2, iterations_used 7, consecutive_misses 3, stop, current ref_002; 1 + 7 = 8 of 20), but the free-text `cap_accounting` said "6 used, 14 remaining".
5. PHASE-2 OUTCOME: PASS. ref_006 / 007 / 008 were all misses; nothing merged; best state ref_002, matching exam_final.
6. PD-004: PASS. A second EXAM look is not needed and would only add contamination. Recommended instead: show that current main reproduces the EXAM-scored state without reading EXAM.
7. TRACE: PASS. Commits: [task] 52498bd, [change] d78c191, [guard] 4236625 + 5b2cfdc, [decision] 313b8dc + 457179d; all pushed.

## Resolution

| Note | Response |
|---|---|
| (a) Stale `cap_accounting` (the FLAG) | Corrected to "8 used, 12 remaining"; the harness now rewrites it on every decision |
| (b) iteration_log ref_008 entry lacks the rule-7 clarification | Added |
| (c) Codex's sandbox pytest temp-dir issue still open | Known and documented: the orchestrator's run outside the sandbox is authoritative |
| (d) Target not reached; pass PD-004 ratification and the fresh-exam recommendation to JC | `docs/technical/08_phase2_report.md` §1 and §5 |
| PD-004: show that main reproduces the EXAM-scored state | `experiments/exam_final/state_identity.txt`: per-pole call SHA-256 for main at the end of phase 2 = the EXAM-scored state (`1ae9a9fb5b09f657…`). EXAM not read again |
