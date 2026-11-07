# ref_005 — REJECTED_PROTOCOL

**Change (Codex):** NONE

**Variable:** None retained (Baseline code → Baseline code; all candidates reverted, git diff clean)

**Hypothesis:** Tested zoom/multi-view fusion, spatial filtering, and pole-score gating; none improved DEV F1. Tests: 48 passed, 1 skipped, 8 setup errors from temporary-directory permissions.

**Decision rule:** {'min_f1_gain': 0.01, 'max_recall_drop': 0.02, 'max_gmp_coverage_drop': 0.02}

- guard failed: {"codex_returncode_0": true, "protected_refs_in_codex_log": [], "files_changed": [], "forbidden_files": [], "non_empty_change": false, "tests_pass": true, "tests_run_by": "orchestrator, outside Codex's sandbox (authoritative; Codex's in-sandbox count can differ because the unelevated sandbox blocks pytest temp dirs)", "one_change_declared": true, "one_change_reviewed_by_orchestrator": "PASS", "auto_pass": false, "orchestrator_note": "Codex reply NONE (rule 7): tried zoom/multi-view fusion, spatial filtering of the zoom light box, and a pole-score floor on DEV; none improved DEV F1; all reverte

**State after:** current = ref_002; iterations used 4; consecutive misses 3; stop = 3_CONSECUTIVE_MISSES

AGENT-DECIDED (mechanical rule), pending JC review.
