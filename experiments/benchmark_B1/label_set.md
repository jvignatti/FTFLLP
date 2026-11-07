# B1 — prediction-blind label set (for JC)

Built per OD-020. **244 candidates**: 232 predicted poles (lit or not) + 12 GMP poles with no predicted pole within 10 m. Display zooms: 243, re-aimed from each pole's own sighting for predicted poles and aimed at the GMP position for GMP-only ones. They are for labelling only; the pipeline is never scored on them.

**Blind mode, verified on the API:** 0 of 244 candidates expose the light call, light score, zoom score, pole score or verifier status. Light boxes are removed from every image. GMP-only candidates show a magenta line at the projected pole position. Every candidate has at least one image.

**Labels:** Light / No light / Not a pole / Can't tell (+ note), walked along the street. After labelling they move outside the repo as exam material (`src/evaluation/`), and B1 is scored **once** with the frozen config.

Requests: 3,486 total; 388 left under OD-018.
