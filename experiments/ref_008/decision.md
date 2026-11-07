# ref_008 — REJECTED_PROTOCOL

**Change (Codex):** NONE

**Variable:** None retained (Original zoom light-call rule → Unchanged; all candidates reverted; working tree clean.)

**Hypothesis:** Four fusion/verification candidates produced DEV F1 values 0.3429, 0.2222, 0.3529, and 0.2609; none improved baseline. Pytest: 48 passed, 1 skipped, 8 setup errors from temporary-directory permissions; full-suite pass unverified.

**Decision rule:** {'min_f1_gain': 0.01, 'max_recall_drop': 0.02, 'max_gmp_coverage_drop': 0.02}

- guard failed: {"codex_returncode_0": true, "protected_refs_in_codex_log": [], "files_changed": [], "forbidden_files": [], "non_empty_change": false, "tests_pass": true, "tests_run_by": "orchestrator, outside Codex's sandbox (authoritative; Codex's in-sandbox count can differ because the unelevated sandbox blocks pytest temp dirs)", "one_change_declared": true, "one_change_reviewed_by_orchestrator": "PASS", "auto_pass": false, "orchestrator_note": "Codex reply NONE (rule 7): four fusion/verification candidates on DEV scored F1 0.3429, 0.2222, 0.3529, 0.2609 vs baseline 0.3636; all reverted; empty diff. Count

**State after:** current = ref_002; iterations used 7; consecutive misses 3; stop = 3_CONSECUTIVE_MISSES

AGENT-DECIDED (mechanical rule), pending JC review.
