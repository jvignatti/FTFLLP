# Audit guide

How to check, from this repository alone, what was done, by whom, and whether the methodology held.

## 1. The rules being audited

- `CLAUDE.md`: project methodology (one change per iteration, isolated answer key, frozen benchmarks, full lineage).
- `docs/technical/06_refinement_protocol.md`: AI refinement phase (roles, DECIDE/EXAM holdout, per-stage commits, stop rules).
- `docs/technical/open_decisions.md`: every owner decision (OD-001 … OD-021) with its reason and date.
- `docs/technical/protocol_deviations.md`: every deviation (PD-001 … PD-005).

## 2. Where each decision is recorded

| Stage | Records | Commits |
|---|---|---|
| Setup, imagery | `experiments/iter_000/` | `Step 0`, `iter_000` |
| Baseline | `experiments/iter_001/` | `iter_001` |
| Pre-GT exploration | `experiments/explore_001/` | `explore_001` |
| Provisional chain (S1–S9) | `experiments/chain_001/summary.md`, `chain.json` | `chain_001` |
| Exam built from the owner's labels | `experiments/ref_001/` | `ref_001 [reference]` |
| AI labelling (Codex) | `experiments/label_001_pilot/`, `label_002/` | `label_NNN [task] [guard] [result]` |
| Refinement iterations | `experiments/ref_002/` … `ref_008/` (task, change, diff, guard, metrics, decision, audit) | `ref_NNN [task] [change] [guard] [run] [decision] [audit]` |
| Codex proposals | `experiments/advise_001/` | `advise_001 [task] [result]` |
| Single EXAM look | `experiments/exam_final/` | `exam [final]` |
| Benchmark B1 (Barre City) | `experiments/benchmark_B1/` | `B1 [setup] [imagery] [frozen run] [label set]` |
| GMP-pole approach (one variable) | `experiments/labelsets_montpelier_gmp/` | `OD-021 [...]` |
| Iteration index | `experiments/registry.csv`, `experiments/iteration_log.md` | — |

**Branches:** every refinement iteration's code change lived on branch `ref/NNN`. Only ACCEPTED changes were merged into `main` (ref/002). All iteration branches are preserved as tags `archive/ref-002` … `archive/ref-008`; for example, `git show archive/ref-007` shows the rejected OWLv2-large change.

**Independent audits:** each refinement iteration was audited by a separate Claude subagent with a fresh context. See `experiments/ref_NNN/audit.md`; the auditors' notes and the responses are in the same file.

## 3. Checks an auditor can run

```bash
python -m pytest -q                     # includes tests/test_isolation.py and tests/test_secrets.py
git log --oneline --grep "ref_007"      # every stage of one iteration
git show archive/ref-004 --stat         # a rejected change, never merged
git tag -l "archive/*"
```

- **Hashes:** data files are referenced by SHA256 in `data/raw/file_hashes.json` and in each record. On Windows, hash the committed blob (`git show <commit>:<path> | sha256sum`), not the checked-out file: line endings can differ.
- **Decisions are mechanical:** recompute any `decision.md` from its `task.json` rule and `metrics.json`.

## 4. What is deliberately NOT in the repository

| Not included | Why |
|---|---|
| Street View images, zoom images | Google Maps Platform terms (OD-007, OD-015); deleted at the end of Phase 1 |
| The owner's labels (DECIDE / EXAM / benchmark / label sets) | Answer key; stored outside the repo and readable only by `src/evaluation/` (enforced by tests) |
| GSV-derived coordinates, corridor files, GMP extracts | Terms and redistribution (OD-006, OD-010) |
| API keys, database passwords, personal email | `.env` is local only (`.env.example` shows the variables); commits use a GitHub noreply identity |

Local-only files are referenced by SHA256 in the committed records, so they can be checked on the original machine.

## 5. Open items for the owner's ratification

- **PD-003:** guard false-positive override added mid-iteration; Codex saw the exam location in protocol text once (no access found).
- **PD-004:** EXAM second look waived (state unchanged; verified by hash).
- **PD-005:** benchmark corridor selected by the orchestrator on the owner's delegation.
- Every `AGENT-DECIDED, pending JC review` entry in `experiments/iteration_log.md`.
