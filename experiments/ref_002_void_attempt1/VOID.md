# ref_002 attempt 1 — VOID (infrastructure), not counted

Codex could not run any shell command: its Windows sandbox is configured as `elevated`, and the elevated setup refresh fails when run unattended ("Failed to create unified exec process: helper_unknown_error: setup refresh had errors"). Codex made no change, read nothing and wrote nothing (empty diff). This is a harness failure, not a tuning attempt, so it uses no iteration and counts as no miss.

**Fix (verified before the retry):** Codex now runs with `windows.sandbox="unelevated"` for these calls only; JC's `~/.codex/config.toml` is untouched. Probes confirmed that sandboxed shell commands work, the project Python sees the GPU (`cuda True`), and writes outside the worktree are denied. The pipeline therefore writes to a git-ignored local folder in the worktree and reads the shared images and caches. ref_001 still reproduces exactly from the shared cache.

The guard worked as designed: automatic checks FAIL (no change, no declared variable).
