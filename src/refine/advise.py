"""Codex advisory round (OD-019): proposals to improve light recognition, incl. new data sources / databases.
Read-only; Codex reads the repo docs (final report, protocol) but no labels or exam. Committed in stages
advise_NNN [task] / [result]; the orchestrator's licence/terms/isolation review is added to the result."""
from __future__ import annotations

import json

from src.refine.codex_runner import run_codex
from src.utils.io import DATA_PROCESSED, EXPERIMENTS, REPO_ROOT, write_json

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["summary", "proposals"],
    "properties": {
        "summary": {"type": "string"},
        "proposals": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "title", "category", "description", "why_it_should_help", "single_iteration_change",
                         "cost_and_effort", "licence_and_terms", "needs_owner_decision", "expected_effect"],
            "properties": {
                "id": {"type": "string"}, "title": {"type": "string"},
                "category": {"type": "string", "enum": ["pipeline_method", "imagery", "data_source", "new_database",
                                                         "labeling", "model", "evaluation"]},
                "description": {"type": "string"}, "why_it_should_help": {"type": "string"},
                "single_iteration_change": {"type": "string"}, "cost_and_effort": {"type": "string"},
                "licence_and_terms": {"type": "string"}, "needs_owner_decision": {"type": "boolean"},
                "expected_effect": {"type": "string"}}}}}}

PROMPT = """You are advising a streetlight-inventory proof of concept (Vermont). Read these files in the current directory:
`docs/technical/07_final_report.md` (results, root causes, next steps), `docs/technical/06_refinement_protocol.md`
(rules), `CLAUDE.md` (methodology), `docs/technical/open_decisions.md` (decisions, esp. OD-010 GMP, OD-015, OD-019),
`config/detection.yaml`, `config/sampling.yaml`, `config/accepted_overrides.yaml`, and skim `src/detection/`,
`src/pipeline/stages.py`, `src/priors/`.

Problem: poles are found well (~84% of utility poles within 10 m) but the LIGHT call (does a pole carry a street-light
fixture?) is weak: precision ~0.4-0.54, recall ~0.65-0.88 on the owner's labels; target is 0.90 / 0.90.
Root causes are in the final report section 5 (resolution, transformers/crossarms look like lights to zero-shot
OWLv2, mis-aimed 30-degree zoom images, exam bias, small exam).

Propose concrete ways to improve light recognition, ranked by expected effect per unit of effort. Cover:
pipeline methods (each expressible as ONE change for the iteration loop), imagery (e.g. aiming, FOV, pitch, other
sources), models (Apache-2.0/MIT/BSD only), labeling strategy, and NEW DATA SOURCES or DATABASES that could supply
streetlight evidence for Vermont (utility/municipal records, tariffs, open data portals, OpenStreetMap, aerial or
night imagery, etc.). For each, state licence/terms issues honestly (Google Maps Platform terms, CC-BY-NC, AGPL are
blockers or need an owner decision), cost, and whether the owner must decide.
Rules: do not open or search for any labels, holdout, exam or ground-truth files; do not modify any file.
Return JSON per the schema (8-15 proposals)."""


def run(advise_id: str = "advise_001") -> dict:
    exp = EXPERIMENTS / advise_id
    rec_dir = DATA_PROCESSED / "refine" / advise_id
    exp.mkdir(parents=True, exist_ok=True)
    (exp / "prompt.md").write_bytes(PROMPT.encode("utf-8"))
    rec = run_codex(PROMPT, REPO_ROOT, rec_dir, schema=SCHEMA, sandbox="read-only",
                    extra=["-c", 'windows.sandbox="unelevated"'], timeout_s=3600)
    out = json.loads(rec["last_message"]) if rec["returncode"] == 0 else {"summary": "codex failed", "proposals": []}
    write_json(exp / "proposals.json", out)
    write_json(exp / "call.json", {k: v for k, v in rec.items() if k != "last_message"})
    return out
