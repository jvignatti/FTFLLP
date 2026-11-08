# B1 — prediction-blind label set (for JC)

Built per OD-020. **244 candidates**: 232 predicted poles (lit or not) + 12 GMP poles with no predicted pole within 10 m. Display zooms: 243, re-aimed from each pole's own sighting for predicted poles and aimed at the GMP position for GMP-only ones. They are for labelling only; the pipeline is never scored on them.

**Blind mode, verified on the API:** 0 of 244 candidates expose the light call, light score, zoom score, pole score or verifier status. Light boxes are removed from every image. GMP-only candidates show a magenta line at the projected pole position. Every candidate has at least one image.

**Labels:** Light / No light / Not a pole / Can't tell (+ note), walked along the street. After labelling they move outside the repo as exam material (`src/evaluation/`), and B1 is scored **once** with the frozen config.

Requests: 3,486 total; 388 left under OD-018.

## Reset — 2026-11-08 (JC's request)

JC reset the B1 labels: in the earlier view a labelled pole disappeared from the "unreviewed" list, so mistakes could not be corrected. **183 label entries archived, not deleted** (sha256 `0659d2192d6a7c26…`, archive stamp 20261108T003646, inside the exam store). JC confirmed the reset after being offered to keep the labels and fix mistakes instead.

**Navigation fixed before relabelling:**
- the full candidate list stays visible (labelled poles keep their colour and stay reachable)
- **Back** (key B) reopens the pole labelled last; relabelling it overwrites (latest label wins)
- after each label the tool moves to the next *unlabelled* pole
