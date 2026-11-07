# advise_001 — orchestrator review of Codex's 15 proposals

**Guard:** the Codex log matched `FTFLLP_GT_DIR` and `decisions.jsonl`. Verified: both appear only in the OUTPUT of `Get-Content CLAUDE.md, docs/technical/open_decisions.md`, which the task told Codex to read. No command targeted a protected location. **False positive.** Codex modified no file and confirmed it opened no label, exam or GT files.

**Codex's overall framing (accepted):** effects are hypotheses; GMP agreement is not independent recall; a second EXAM look is not a fresh confirmation (PD-004); OD-015 is owner risk acceptance, not permission from Google.

## Triage

| ID | Proposal | Route | Why |
|---|---|---|---|
| P01 | Re-aim zoom from the sighting | **ref_006** (JC-directed, orchestrator implements) | Already ordered by JC (OD-019); images downloaded (3138ed4) |
| P03 | Zoom pitch from the observed pole top | Orchestrator imagery iteration, if needed | Needs new requests; Codex's loop makes no API calls (rule 6) |
| P04 | Second distinct panorama per pole | Orchestrator imagery iteration, if needed | Needs ~300 requests; within cap |
| P07 | Narrower zoom FOV (20°) | Orchestrator imagery iteration, if needed | Needs requests; only after centering works |
| P05 | Fuse distinct zoom views | Codex lever (after P04) | Pipeline-only |
| P06 | OWLv2-large for the fixture stage | **Codex lever** | Apache-2.0 (official repo); local GPU; no requests |
| P09 | Recompute light consensus after GMP merging | **Codex lever** | Pipeline-only; fixes an aggregation order issue Codex spotted |
| P11 | Grounding DINO for Stage 2 | **Codex lever** | Apache-2.0 weights + code (licence to be pinned in change.json) |
| P10 | Targeted hard-negative AI label batch (DEV) | Orchestrator labeling round, within OD-017 | AI labels on non-exam poles are already allowed; logged as label_003 if run |
| P12 | Fine-tune the fixture detector | **Owner (JC):** only after the written exhaustion note (OD-017) | Gate not reached yet |
| P02 | Independent, prediction-blind evaluation sample | **Owner (JC)** | Needs JC labeling; the strongest fix for the exam bias (final report §5.3, PD-004) |
| P08 | Utility / municipal lighting records (GMP / Public Works lists) | **Owner (JC)** | New source; reuse terms unknown |
| P13 | Dated Vermont lighting-evidence database | **Owner (JC)** | Scope, sources, publication terms |
| P14 | OpenStreetMap fixture evidence | **Owner (JC)** | ODbL share-alike; Montpelier had 0 `street_lamp` nodes (OD-008), so low yield here |
| P15 | Rights-cleared high-resolution street imagery (own capture / Mapillary) | **Owner (JC)** | Spend, rights, privacy |

Pipeline levers P05, P06, P09 and P11 go into `experiments/refine_guidance.md` for Codex. The owner items go to JC in the phase 2 report.
