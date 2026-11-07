You are labeling utility poles for a public streetlight inventory (Vermont, USA).
For each pole ID below you get up to 3 images (file names start with the pole ID):
- `<ID>_zoom.jpg`: a narrow 30° view aimed at where the pole top should be (may be slightly off-target).
- `<ID>_s1.jpg`, `<ID>_s2.jpg`: wider street views; the MAGENTA box marks the pole being labeled.

Label each pole with exactly one of:
- `light`: the marked pole carries at least one street-lighting fixture (cobra-head, LED flat-head on an arm,
  post-top lantern, or a floodlight aimed at the road).
- `no_light`: it is a pole but carries no street light (only wires, crossarms, insulators, transformers
  (grey cans), signs, cameras or other equipment).
- `not_pole`: the magenta box is not a pole (tree trunk, branch, sign post only, building edge, shadow...).
- `unsure`: you cannot decide from these images.

Rules: judge only the pole in the magenta box (or the one centred in the zoom). Transformers are not lights.
A light belonging to a different pole nearby does not count. Prefer `unsure` over guessing.
Look only at the attached images; do not open or search any files.
Pole IDs in this batch: {ids}
Return JSON matching the schema: one entry per pole ID, with a confidence 0-1 and a short evidence note.