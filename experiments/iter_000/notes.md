# iter_000 — imagery manifest

**Date:** 2026-11-04
**Corridor:** montpelier_main (Berlin St + River St, 2,801.7 m; PD-001), sha256 025bef2e…f927

## Sampling (free metadata endpoint)

| Item | Value |
|---|---|
| Sample points (10 m) | 282 |
| Metadata status | OK 282 / ZERO_RESULTS 0 |
| Unique panos | 273 |
| Pano offset from corridor | median 0.5 m, p95 1.5 m, max 2.8 m (none > 10 m) |
| Pano spacing along line | median 10.2 m, max gap 18.6 m |
| Planned image requests | 1,092 (273 × 4 headings), pre-approved (≤ 2,500), est. cost $0 |

## Download

- 1,092 billable requests, 1,092 images, 0 retries left unresolved, 0 repeated keys. 93 MB on local disk (gitignored; deleted at end of Phase 1, OD-007).
- Integrity: all files match their manifest SHA256, all 640×640, 0 near-blank, 0 byte-identical duplicates.
- Manifest `data/raw/images/manifest.parquet` sha256 7f07be77a55b4169704667cc521252cf4e9f872954dd3e4b85bd1f7b141e47b9 (registered).

## Sanity check (runbook 2.7)

10 random images (seed 42; ids 483, 140, 89, 845, 731, 811, 287, 441, 1087, 824) viewed as a contact sheet. All show the intended framing: diagonal view of one roadside, road edge visible, pitch +10° keeps pole bases and tops in frame. Wooden distribution poles appear in most frames. Luminaires are only a few pixels at thumbnail size, as expected for Stage 2.

## Capture dates (runbook 2.8)

| Year | Panos |
|---|---|
| 2026 | 215 |
| 2025 | 37 |
| 2022 | 1 |
| 2019 | 20 |

Most imagery is recent (2025–2026), so it should not predate LED conversions. **Flag for JC:** the 20 panos from 2019-07 form one continuous stretch, 250–450 m from the Berlin St end. Lights in that block could have changed since 2019, so check `date_mismatch` there during FN review.

## Decision

**Manifest ACCEPTED** — AGENT-DECIDED, pending JC review. All iterations on this corridor use this manifest unless the iteration's single change is sampling. The Google key is no longer needed for iter_001–005 (cache only); it is needed again for the benchmark runs.
