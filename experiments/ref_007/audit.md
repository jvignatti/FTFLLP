# ref_007 — independent audit (Claude subagent, fresh context)

VERDICT: PASS

1. ONE CHANGE: PASS. `git show --stat ref/007` (df8a396): 2 files, +9/−5. The zoom scorer moves to OWLv2-large (plus its cache key); `local_files_only` is added for offline loading. One idea, matching change.json.
2. SCOPE: PASS. Only src/detection/owlv2.py and src/detection/zoom_score.py changed.
3. ISOLATION: PASS. Only DEV numbers and decisions in the task and guidance; no protected references.
4. LICENCE: PASS (with defect). Apache-2.0, revision 95e26936… pinned and identical everywhere. Defect: the model id and revision are hard-coded in zoom_score.py rather than config; not merged, so the config snapshot is unaffected.
5. DECISION: PASS. F1 +0.0162 (passes), recall drop 0.0589 (fails, max 0.02), coverage drop 0 (passes). MISS is correct. Granularity: 1 light of 17 = 0.0588 recall, about 3× the limit, so the recall condition is a hard "no light lost" veto on DECIDE. Here it vetoed TP 15→14 with FP 13→10. The recall intervals overlap heavily.
6. STATE: PASS. iterations_used 6, consecutive_misses 2, stop null, current ref_002; 1 + 6 = 7 of 20 phase iterations used.
7. TRACE: PASS. Commits: [task] a4f0900, [change] 5cdab1c (branch df8a396, "Authored by Codex"), [guard] 4636213 + 7b13c64, [run] e355b35, [decision] f5171b7. Not merged; ref/007 on origin. Registry and log rows name Codex.

## Auditor notes and orchestrator responses

| Note | Response |
|---|---|
| The [decision] headline quoted the passing F1 condition, not the failing recall drop | Harness now prefixes each condition with FAIL/pass and puts the first failure in the headline (from ref_008's decision on) |
| Registry model column doesn't say OWLv2-large was tested | The change description column carries it; acceptable |
| A resubmission must move the model id and revision into config | Will be required in the guard review if the idea returns |
| The 1/17 granularity makes the recall condition a "lose no light" veto; JC may want to decide whether that is intended | Goes to JC in the phase-2 report as a pre-declared protocol question; ref_007 is not re-decided |
