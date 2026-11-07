You are advising a streetlight-inventory proof of concept (Vermont). Read these files in the current directory:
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
Return JSON per the schema (8-15 proposals).