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

## OD-010 — GMP pole layer as a ground-truth source

**Status:** OPEN — raised 2026-11-04 (found by JC)
**Blocker for:** nothing tonight; affects GT quality and the pole-stage metric
**Source:** "VT Green Mountain Power Pole Data", VCGI open data (item c3bf0ffe13824411bba3b2450aae7159), FeatureServer `FS_VCGI_OPENDATA_Utility_GMP_Poles_point_SP_v1`, EPSG:32145, 318,175 poles statewide. Licence text: VCGI no-warranty disclaimer (no explicit redistribution terms; check before publishing anything derived).
**What CC checked (schema and statewide attribute counts only; no features or coordinates read):**
- No streetlight/luminaire field on the pole layer. `HDWRATTACH`, `DEVPREC`, `COLLECTDEV` are empty statewide.
- `POLEUSE` values: DIST 272,377 · TRANS 18,111 · SEC 10,896 · STUB 7,381 · PB 5,844 · **ORN 2,390** (likely ornamental/decorative light standards) · UNDER 800 · MA 371 · FO 4 · MB 1.
- The item description mentions a **pole-attachments table**, available only in the full file-geodatabase download (Google Drive link in the item). It may list streetlight attachments; JC to check.
**Why it matters:** GSV-independent pole positions, so `source = utility_record` instead of `gsv_visual`, for the pole stage (OD-002) and possibly luminaires (ORN poles, attachments table).
**Constraints (isolation):**
1. JC downloads and filters it in ArcGIS, merges it into GT with `source = utility_record`, and exports to `$FTFLLP_GT_DIR` as usual. CC never downloads the features.
2. It may not also become a pipeline input (e.g. snapping detections to known poles). That would be "using GT to seed detections" (02 §8). Using it as a prior is a separate future decision, and it would disqualify the layer as GT.
3. Positional accuracy is unknown (`DEVPREC` empty). Check it against JC's DEV points before trusting it for localization metrics.
4. GMP-owned poles only. City-owned metal standards and other utilities' poles are missing, so pole-stage recall against this layer alone is a lower bound on coverage.
**Owner:** JC

## OD-011 — Luminaire crop width

**Status:** OPEN — raised 2026-11-04 by JC (JC asked for "OD-007"; renumbered because OD-007 is the closed GSV-storage decision and OD-010 is the GMP layer)
**Context:** Spec said "expanded 60% horizontally"; implemented as 1.6× pole bbox width. In the image, a pole is often only 10–20 px wide, while a cobra-head arm reaches 2–3 m out from the pole. If OWLv2's box covers only the shaft, a crop 1.6× its width never reaches the fixture. Every arm-mounted light would then show up as `missed_luminaire`, which looks like a threshold problem but isn't. Arm length in the image scales with pole height, not shaft thickness.
**Options:** (a) keep 1.6× width (`width_rule: "1.6x_bbox_width"`, current); (b) width = 0.6 × pole bbox height, centred (`width_rule: "0.6x_bbox_height"`).
**Decision rule:** if `missed_luminaire` dominates the iter_001/002 FN review and 3–4 DEV crops show the fixture cut off, run (b) as the next single-change iteration, ahead of the threshold sweep. Sweeping thresholds on crops that can't contain the fixture would be wasted work.
**Enforcement:** `config/iteration_plan.yaml` → `gates.iter_003.status: pending`. The runner pauses before iter_003 (a pause, not a kill-switch stop) until JC sets `cleared` or inserts the ready-made candidate entry from that gate.
**Related:** OD-012. The wide "lamp post" boxes seen in the smoke test cover the arm, so the crop question depends on which box survives.
**Owner:** JC

## OD-012 — Nested pole boxes survive NMS

**Status:** OPEN — raised 2026-11-04
**Finding:** JC suspected NMS ran per text query. Checked: it does **not**. Each OWLv2 box takes its max-scoring query, and a single class-agnostic NMS (IoU 0.5) runs over all boxes (`src/detection/owlv2.py`, `detect_poles`). On 4 synthetic smoke images, every pole kept two boxes: a wide "lamp post" box (≈100 px, shaft + arm + fixture, score ≈0.6) and a narrow shaft box (≈14 px, "utility pole"/"street light pole", score ≈0.2). IoU was 0.11–0.13, while 82–92% of the narrow box lay inside the wide one. IoU-NMS cannot suppress nested boxes of very different widths.
**So:** not a bug and not a protocol deviation. The code does what the spec says, and no baseline needs a rerun (nothing has been evaluated yet).
**Side effects (JC):** inflated `n_observations`; two slightly different base pixels pull the merged location; at eps 3 m (iter_005) pairs may stop merging and appear as `fp_duplicate`. **Also seen:** the wide box's bottom-centre is the middle of pole+arm, ≈44 px off the shaft. That is ≈5° of azimuth, ≈1.3 m lateral error at 15 m. iter_004 (SAM 2 mask bottom) partly addresses this.
**Candidate single change (not scheduled):** containment suppression: drop a box when ≥ X% of it lies inside a higher-scoring box (intersection over smaller area). This changes detection behaviour, so it is an iteration with its own accept/reject.
**Caveat:** synthetic images only; check the box-pair rate on real iter_001 detections.
**Owner:** JC

---

### Decisions recorded 2026-11-04 (after JC's iter_001 QA-map review)

**OD-010 → DECIDED by JC: GMP is a pipeline verifier, not ground truth.** JC: GMP poles should "drag" the points the inference finds, while detections can still challenge GMP when they are inconsistent, and GMP should help tune the geometry ("learn how to approximate coordinates from the pictures").
- Implementation: `src/priors/` (poles + lines within 30 m, hashed under `priors`); `geolocation.gmp_prior` (snap ≤ 10 m, merge, `challenge` / `gmp_position_challenged` flags); camera-height calibration from GMP-verified sightings.
- **Consequence:** GMP can never be ground truth. GT positions must come from aerial (VCGI ortho), field, posted references or `gsv_visual`, never copied from GMP. The GT guide is updated accordingly. Scoring against GMP is reported only as "GMP agreement".
- GMP lines: their vertices are pole positions, so they carry the same constraint. Fetched (14 features), not yet used.
- Corridor snapshot: 99 GMP poles within 30 m (DIST 81, SEC 10, STUB 7, TRANS 1; no ORN). City-owned standards are not in GMP and are the expected `challenge` assets.

**OD-011 → DECIDED by JC: option (b), 0.6 × pole bbox height, runs as iter_003** (approved reorder). JC's 21 reference screenshots show the fixture at the end of an arm on every pole.

## OD-013 — Reference screenshots as Stage-2 exemplars

**Status:** OPEN — raised 2026-11-04
**Context:** JC added 21 Street View screenshots of lit poles to `data/raw/T1-ml/` (gitignored) so the system can "learn what to look for". OWLv2 supports image-guided queries, so they can serve as exemplars without fine-tuning.
**Constraint:** JC says the set is mixed: some are on this corridor (VAL), some from other towns. Using corridor screenshots would give the pipeline point-level knowledge of VAL (02 §8).
**Decision needed:** JC moves the corridor screenshots to `data/raw/T1-ml/corridor/` (kept out) and confirms none come from a future benchmark town. The rest can then be an exemplar iteration. They also need a licence note: they are GSV-derived, local only, deleted with the imagery at the end of Phase 1.
**Owner:** JC

## OD-014 — Using JC's review labels (audit loop) without leaking into VAL

**Status:** OPEN — raised 2026-11-05
**Context:** `python -m src.cli review` lets JC accept/deny each predicted pole and label each sighting's yellow box (light / not a light). These are this project's own audit-loop labels, the only labels CLAUDE.md allows for Level 3 training. They are stored in `data/processed/audit/decisions.jsonl` (gitignored), never read by `src/evaluation/`, and do not touch the 0.50 recall floor or kill switch.
**Constraint:** the reviewed poles are on the Montpelier corridor, which is VAL. Tuning or training Stage 2 on labels of VAL poles and then scoring VAL on those same poles is point-level tuning on VAL (02 §8).
**Options:**
- (a) Audit labels only describe and diagnose (precision on reviewed poles, FP categories). No parameter is chosen from them.
- (b) Reviewed poles become a held-out **AUDIT** split: anything within `match_radius_m` of a reviewed pole is excluded from VAL metrics, as DEV is now, and labels can then drive Stage 2 (exemplars, threshold calibration, later fine-tuning). VAL shrinks accordingly.
- (c) Review a different stretch or town (not a benchmark) for training labels; keep Montpelier VAL clean.
**Recommendation:** (b) for tonight's refinement, (c) before any Level 3 training.
**Owner:** JC

---

### Decisions recorded 2026-11-06 — AI refinement phase (protocol: `06_refinement_protocol.md`)

## OD-015 — Codex (OpenAI) sees Street View imagery, labels and tunes

**Status:** CLOSED 2026-11-06 — decided by JC
**Decision:** Codex may look at Street View images, label them, and tune the pipeline. Claude keeps the discipline, guidance and accountability. JC: "both images codex and labeling, also tuning, claude control the discipline, the guidance and the accountability."
**Effect on earlier decisions:** narrows OD-007. Images still stay on this machine's disk and are never committed or published, but image content is now sent to OpenAI for labeling and tuning. The README "no paid vision API" line and `docs/policy/01_licensing_and_terms.md` are updated to say so. JC accepts the Google Maps Platform terms risk for this proof of concept.
**Owner:** JC

## OD-016 — Accuracy target and its answer key

**Status:** CLOSED 2026-11-06 — decided by JC
**Decision:** target is light-call precision ≥ 0.98 **and** recall ≥ 0.98. All 127 human-labelled poles are exam material, never used for tuning or training: spatial blocks are split into DECIDE (scores each iteration) and EXAM (scored once at the end). Wilson 95% intervals are always reported. With ~16 lights per side, the intervals will be wide, and the final report must say so.
**Known bias:** human labels come from predicted-lit lists, so recall is measured only over lights detected at least once.
**Owner:** JC

## OD-017 — Fine-tuning on human + AI labels (exception to the Level 3 rule)

**Status:** CLOSED 2026-11-06 — decided by JC ("yes, on yours + AI labels")
**Decision:** after a zero-shot plateau and a written exhaustion note, models may be fine-tuned. Because JC's labels are the exam (OD-016), training uses **AI labels only**, on non-exam poles, and only if Codex agrees with JC on the DECIDE poles at ≥ 0.90 light/no-light accuracy. Apache-2.0 / MIT / BSD only.
**Owner:** JC

## OD-018 — Stop rules for the autonomous refinement loop

**Status:** CLOSED 2026-11-06 — decided by JC (keep CLAUDE.md caps)
**Decision:** at most 20 phase iterations (ref_002 … ref_020); stop after 3 consecutive misses; at most 2,000 more Street View requests ($0 within the free tier); every CLAUDE.md hard rule still applies. On any stop: full report, then wait for JC.
**Owner:** JC

## OD-019 — Refinement phase 2: target 0.90, re-aimed zoom, Codex proposals

**Status:** CLOSED 2026-11-07 — decided by JC: "re-aim the zoom images and keep refining until 90% accuracy. I said 98 but 90 is when we start talking of effectiveness. Also let Codex suggest how to improve the recognition of the lights and perhaps creating new databases or suggestions."
**Decision:**
- **Target:** light-call precision ≥ 0.90 **and** recall ≥ 0.90 on DECIDE, then confirmed on EXAM (second look, PD-004). "Accuracy" is read as precision and recall, the same structure as OD-016, which is stricter than raw accuracy.
- **Loop restarts as phase 2** (`ref_006 …`). The consecutive-miss counter is reset by JC's instruction. The other caps carry over: CLAUDE.md allows 20 phase iterations and 5 are used (iter_001, ref_002–005), so 15 remain; at most 2,000 extra Street View requests since OD-018.
- **Re-aimed zoom** (JC-directed): each pole's zoom image is aimed from the pole's direction in its own best Street View sighting (pixel → azimuth, no map-position error). It runs as one iteration, implemented by the orchestrator and decided by the DECIDE rule like any other change.
- **Codex proposals:** Codex writes improvement proposals (methods, data sources, new databases). The orchestrator reviews them for licence, terms and isolation. Proposals that only change the pipeline go into the guidance file; anything needing a new data source or spend goes to JC.
**Owner:** JC

## OD-020 — Benchmark B1: Barre City S Main St, labelled prediction-blind by JC

**Status:** CLOSED 2026-11-07 — decided by JC ("choose another town or path, perhaps in Barre or Waterbury, and I will qualify the runs; after that we can establish that as a benchmark and move back to Montpelier with a fresh run with that criteria"). Partly resolves OD-001.
**Choice (orchestrator, on JC's delegation):** Barre City **S Main St**, 11 VCGI road segments, 1,824 m, GMP territory with 88 GMP poles within 30 m. Barre City N Main St (3.5 km) would exceed the remaining request cap (~1,700 vs 1,563). Waterbury N Main St is broken into 10 pieces.
**Frozen before any imagery:** `config/frozen/b1_barre_frozen.yaml` = the ref_002 state (best accepted). It is never changed for B1.
**Labelling criteria (pre-registered; the same criteria apply to the fresh Montpelier run):**
1. Candidate set = **every predicted pole** (lit or not) **plus every GMP pole with no predicted pole within 10 m**, so missed poles and missed lights can be labelled. This removes the predicted-lit bias of the Montpelier exam (phase-2 report finding 1).
2. JC labels each candidate light / no_light / not_pole / unsure. The pipeline's light call is hidden in the labelling view.
3. JC can also mark a light the candidate set missed entirely (`missed_light`), with a note.
4. Labelling imagery: the 90° sightings plus a zoom image aimed for display (re-aimed from the sighting for predicted poles, aimed at the GMP position for GMP-only candidates).
5. B1 is scored **once** with the frozen config, reported with Wilson intervals, and **never used to choose or tune anything**.
**Budget:** about 1,100 Street View requests (720 for 90° views, ~180 pipeline zooms, ~180 display zooms, plus GMP-only candidates), within the 1,563 left under OD-018.
**Owner:** JC

## Finding F-1 — Dedup merges different poles into one asset (found by JC while labelling B1)

**Status:** OPEN — observed 2026-11-07
**Observation:** in B1's label view, JC noticed that a candidate's second and third pictures sometimes show a **different object**. The DBSCAN merge (eps 5 m), plus GMP snapping, groups sightings of distinct nearby poles into one asset. With the any/consensus light rule, a light on one pole can then be credited to a merged neighbour (false lights), and positions blur.
**Immediate fix (labelling only):** blind label sets show **one** picture per candidate: the pole's best sighting (highest pole score, 8–20 m) with the magenta box on exactly the object to label. Each label stores that `label_target` (image + box), so B1 is scored per object, not per merged group.
**Pipeline follow-up (Montpelier fresh run, one change each):** merge only sightings whose rays agree (triangulation, deferred list), tighter eps (deferred eps sweep), or recompute the light call per member after merging (Codex P09).
**Owner:** JC / CC

## OD-021 — One variable at a time: poles from the GMP database, then light / no light only

**Status:** CLOSED 2026-11-08 — decided by JC. "Let's focus on marrying the light poles first, which we have the database for, and then use them for which ones are lights or not. I'm introducing so many variables in a single run (is light, is not pole, is not sure, not light), that is against my methodology."
**Decision:**
- **Poles come from the GMP pole database**, not from detection. Each GMP pole gets one picture chosen by camera geometry: the nearest existing 90° view that covers the GMP position at 8–20 m, with the pole's projected position marked. No separate check of the match (JC: trust the geometry).
- **One labelling variable:** Light / No light. A **Skip** key records that the pole was skipped; skipped poles are excluded from scoring and are not a third answer.
- **Order:** Montpelier (Berlin St / River St, 99 GMP poles) first, then Barre City (B1, 88 GMP poles) as the benchmark with the same procedure.
- **Pipeline output to score:** for each GMP pole, the light call of the predicted pole snapped to it by the GMP verifier. A GMP pole with no snapped prediction counts as "no light".
- **Imagery:** existing images only (no new Street View requests).
**Supersedes for labelling:** the four-way labels of OD-020 (B1's previous label set is not used).
**Owner:** JC

**OD-021 finding (2026-11-08, before any light call):** geometry alone does not reliably mark the GMP pole. On the 98 Montpelier pictures, the projected GMP position falls a median of 28 px (≈1.0 m) from the nearest detected pole in the same image (p75 46 px ≈ 1.7 m, p90 67 px ≈ 2.4 m). Only **28 of 98 (29%)** land within a pole's width. Cause: GMP positional accuracy combined with Street View camera position, typically 1–2 m, with 2–3 poles in many frames. Claude's first light analysis is **paused** until JC decides how poles are matched to pictures.

**OD-021 matching rule (JC, 2026-11-08; fixed before it was applied):** each GMP pole is matched to the **detected pole** (Stage-1 box from the existing detection cache) in its chosen picture whose box centre is nearest the projected GMP position, if the offset is ≤ **2.5 m** (pixel offset × view distance ÷ focal length). That pole gets the magenta box. If no detected pole is within 2.5 m, or no view covers the pole, the GMP pole is **auto-skipped** (excluded from scoring) and the reason is recorded.

**OD-021 comparison (2026-11-08): Claude's calls vs JC's blind labels, Montpelier GMP poles (89 matched):** on the 48 poles both judged, agreement is **47/48 (0.979, Wilson 0.891–0.996)**; Claude's light precision vs JC 0.94 (16/17), recall 1.0 (16/16). The one disagreement is GMP 52191 (Claude light at medium confidence, JC no light). JC skipped 3 poles and Claude 40. JC labelled 36 of Claude's skips "no light" and 2 "light". JC's observation: the marking "sometimes marks a branch or another pole instead of the right one, hard to tell". This matches Claude's 24 "box not on a pole" skips. **Open issue:** where the box is on the wrong object, a "no light" label describes the marked object, not the GMP pole, so pole matching and light are still entangled for those poles.

**OD-021 match pass (JC, 2026-11-08):** pole matching becomes its own pass, with one variable: for each GMP pole's picture, **"is the magenta box on the pole the GMP position points to?" Right pole (yes) / Wrong object (no) / Skip**. The picture is the same as in the light pass, plus a line at the projected GMP position. Claude analyses first; JC scores blind; then they are compared. **Light / no-light labels count only for poles confirmed as the right pole.** Answers are stored as `match_yes` / `match_no` / `skip`, separate from light labels.

**OD-021 match pass result (JC, 2026-11-08):** JC answered "right pole" for all 89 pictures and concluded: *"the georeference is right, the square aiming the object is not."* Recorded as JC stated it: the projected GMP position (cyan line) is on the correct pole in all 89 pictures; the detector's box (magenta) is the unreliable part. Consequence: the pole is defined by the GMP position, not by the detector box.

**Best-run summary (2026-11-08), against JC's blind labels on Montpelier GMP poles:**

| Run | Measured on | Result |
|---|---|---|
| Automatic pipeline, best state ref_002 (light call per GMP pole via the GMP verifier) | 86 poles labelled light/no light | **66% agreement** (57/86, Wilson 0.56–0.75); light precision 0.37, recall 0.83 |
| AI visual review (Claude), one picture per pole | 48 poles both judged | **98% agreement** (47/48, Wilson 0.89–0.996) |
| GMP georeference | 89 poles | correct on 89/89 (JC) |

## OD-006 — Public release → DECIDED 2026-11-08 by JC: make the repository public

Branches ref/002–ref/008 are archived as tags `archive/ref-NNN` (rejected changes stay out of main), and the repository is made public after an audit scan (keys, personal email, imagery, GSV-derived coordinates) is shown to JC.
