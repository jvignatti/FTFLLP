# 01 — Licensing and Terms

**Document:** `docs/policy/01_licensing_and_terms.md`
**Created:** 2026-11-03

## 1. This repository

- License: Apache 2.0. Owner: Jean Carlo Vignatti.
- Built as an independent open-source project using publicly available services. Not a VTrans product; a state agency may adopt it.
- No monetization.

## 2. Google Street View

- Imagery is accessed through the Google Maps Platform Street View Static API with the user's own key and billing.
- Google Maps Platform Terms restrict how content may be stored and used, including using it to create or augment other mapping datasets. This POC uses GSV knowingly to prove the method.
- Consequences built into the project:
  - Imagery is never committed or redistributed.
  - GSV-derived asset coordinates are not published in the repo.
  - Imagery access sits behind one interface (`src/imagery/`), so an implementing team can swap in a source it has rights to (OD-003).
- Anyone reusing this code is responsible for their own compliance with the terms of whatever imagery source they use.

### 2.1 Scope of this proof of concept (stated openly)

- This was a **small sample**: one ~3-mile corridor in Montpelier plus a few benchmark areas, to test whether the method works at all.
- Google's terms also restrict storing and caching Street View content. To iterate within budget, this POC kept images on one local machine. That is a risk the project owner accepted knowingly for the POC only (OD-007). The images were never committed or shared and are **deleted at the end of Phase 1**.
- **This is not a production path.** A real statewide inventory built on Street View would need an agreement with Google. Otherwise it should use an imagery source the implementing team has rights to (VTrans ARAN, Mapillary, state oblique imagery; OD-003). The pipeline keeps imagery behind `src/imagery/` so that swap is one module.

### 2.2 AI refinement phase (OD-015, 2026-11-06)

From the refinement phase on, Street View image content is sent to OpenAI (Codex) so it can label poles and tune the pipeline. Images still live only on the local machine and are never committed or published. JC accepted this added terms risk for the POC. A production run must use imagery the implementing team has rights to send to its AI providers.

## 3. Models and dependencies

- Only Apache 2.0 / MIT / BSD dependencies and weights in the pipeline.
- Each model's license and revision is logged in every `config_snapshot.yaml`.
- Known exclusions unless a decision is recorded: AGPL detectors (e.g., Ultralytics YOLO), weights trained on non-commercial datasets (e.g., Mapillary Vistas, CC-BY-NC-SA), non-commercial depth model sizes.

## 4. Ground truth

- Created by JC by visual verification and from posted reference coordinates. Kept outside the repo.
- Only hashes are tracked.
