# Open Decisions

**Document:** `docs/technical/open_decisions.md`
**Created:** 2026-11-03
**Purpose:** Living tracker for unresolved methodological decisions. Entries are closed, not deleted.

---

## OD-001 — Benchmark areas

**Status:** OPEN
**Blocker for:** benchmark runs (not for tonight)
**Decision required:** Which 2 towns plus 1 rural corridor, and their exact geometry.
**Considerations:** Each should differ from Montpelier in at least one way: road type, pole type (wood vs metal standards), density, terrain. The rural area should have sparse lighting, so precision is tested where most poles have no light. Similar length (~3 mi) keeps cost comparable.
**Owner:** JC

## OD-002 — Pole-stage ground truth

**Status:** CLOSED 2026-11-03 — (a) Yes
**Blocker for:** pole-stage metrics
**Decision required:** Does GT include non-lit poles?
**Options:** (a) Yes: pole-stage recall and precision are measured, and Stage 1 vs Stage 2 failures can be separated. (b) No: only the luminaire stage is measured; pole-stage quality is judged visually.
**Decision:** (a). JC marks non-lit poles (`has_luminaire = false`) while building GT, so FN review can separate `missed_pole` from `missed_luminaire`.
**Owner:** JC

## OD-003 — Imagery source beyond the POC

**Status:** OPEN (decided for Phase 1: GSV)
**Decision required:** Which imagery a state implementation uses.
**Context:** Google Maps Platform terms restrict building other mapping datasets from GSV content. The POC proves the method; an implementing team may swap the source (VTrans ARAN imagery, Mapillary, state oblique imagery). The pipeline keeps imagery access behind one interface (`src/imagery/`) so the swap is one module.
**Owner:** implementing team

## OD-004 — Luminaires per pole

**Status:** OPEN — working assumption: 1
**Context:** JC's stated rule is one luminaire per pole in Vermont. Public sources checked on 2026-11-03 did not confirm or rule it out. GMP's outdoor lighting tariff bills lighting per light and pole rental per pole, without addressing multiple lights on one pole. Twin-arm poles are common on divided highways in other states.
**Decision:** Asset unit stays the pole (one asset). `luminaire_count` is recorded with default 1, so the rule holds without the schema depending on it. If any count > 1 appears in VAL review, JC confirms on site.
**Owner:** JC

## OD-005 — Camera height

**Status:** OPEN — default 2.5 m
**Context:** Ground-plane ranging depends on camera height above the road. Google does not publish a value for each vehicle. Default 2.5 m, checked against DEV points during iter_001.
**Owner:** CC, reviewed by JC

## OD-006 — Public release of results

**Status:** OPEN
**Decision required:** What is published when the repo goes public.
**Default:** code, methodology, configs, aggregate metrics, and iteration logs only. No imagery and no GSV-derived asset coordinates (see `docs/policy/01_licensing_and_terms.md`).
**Owner:** JC

## OD-007 — Storing GSV imagery for the POC

**Status:** CLOSED 2026-11-03 — risk accepted by JC
**Context:** Google Maps Platform terms restrict storing and caching Street View content, not only building derived datasets. The pipeline keeps images on local disk so iterations can re-run detection without re-requesting (re-fetching per iteration would exceed the 9,000-request cap by about iter_004).
**Decision:** JC accepts the risk for this proof of concept only. Images stay on the server's local disk, are never committed or shared, and are deleted at the end of Phase 1. The repo states openly that this was a small sample and that a real implementation needs an agreement with Google or a different imagery source (OD-003).
**Owner:** JC

## OD-008 — Ground-truth sources

**Status:** CLOSED 2026-11-03
**Context:** Checked 2026-11-03: no open streetlight data exists for Montpelier. OpenStreetMap has 0 `highway=street_lamp` nodes in the Montpelier area (166 `power=pole` nodes, none tagged lit/unlit); the Vermont Open Geodata Portal catalog has no lighting or pole layer; City GIS and E911 layers have no streetlights.
**Decision:** JC builds GT from mixed sources and tags every point's `source`: `aerial` (e.g. VCGI orthophotos), `field`, `posted_reference`, `utility_record` (from a request to Montpelier Public Works or Green Mountain Power), or `gsv_visual`. Points confirmed only from GSV are circular (same imagery, dates, occlusions as the pipeline), so every evaluation reports VAL recall with and without `gsv_visual` points. Claude Code never builds or opens GT; it receives hashes only.
**Owner:** JC

## OD-009 — Recall hard floor and the baseline

**Status:** CLOSED 2026-11-03 (set before any result exists)
**Context:** CLAUDE.md: "Hard stop if luminaire recall on VAL < 0.50 at any accepted iteration." A zero-shot baseline below 0.50 would end the project at iter_001.
**Decision:** iter_001 is a reference, not subject to the floor. The 0.50 floor applies from iter_002. If no iteration reaches 0.50 by iter_005, full stop and root cause.
**Owner:** JC
