# Protocol Deviations Log

**Document:** `docs/technical/protocol_deviations.md`
**Created:** 2026-11-03
**Purpose:** Permanent record of deviations from CLAUDE.md protocol. Each entry documents what happened, why, and the disposition. Append-only.

---

<!-- Template
## PD-NNN — <title>

**Date:**
**Protocol:** CLAUDE.md — "<rule>"
**What happened:**
**Reason:**
**Impact on results:**
**Disposition:**
-->

## PD-001 — Corridor built from JC-selected segments instead of an ArcGIS export

**Date:** 2026-11-04
**Protocol:** CLAUDE.md, Hard Blocker 1: "exported by JC from ArcGIS as GeoJSON … Claude Code does not draw or infer the corridor."
**What happened:** JC selected road segments in the VCGI layer "VT Data - Broadband RDS 2021" (PSD MapServer layer 52) and sent their OBJECTIDs. CC fetched exactly those features, merged them with `shapely.ops.linemerge` without adding, moving or removing any vertex, oriented the line to start at Berlin St, and wrote `data/raw/corridors/montpelier_main.geojson` (EPSG:4326). No geometry was drawn or inferred.
- Used (10): 14965, 15103, 15316 (Berlin St); 15411, 15479, 14945, 15448, 15254, 15231, 15111 (River St). They merge into one continuous line with no branches.
- Not used (8, Barre St): 15362, 15442, 15483, 15421, 15223, 15255, 15308, 15375. They form a separate piece whose nearest point is 150 m from the main line. JC chose "Berlin + River only" rather than adding linking segments or a second corridor.
**Reason:** JC's selection was made in the source layer instead of ArcGIS; the merge is mechanical.
**Impact on results:** The corridor is 2,801.7 m (1.74 mi) against the "~3 mi" in CLAUDE.md, so expect ~280 panos and ~1,100 images instead of ~1,900. Same corridor for all iterations. SHA256 registered: 025bef2e187a513afd494c83204f4a0a2e51bd86270abe24bd0d0ef66620f927.
**Disposition:** Accepted by JC (corridor choice confirmed 2026-11-04). JC should check that GT covers the same extent (30 m buffer, `evaluation.corridor_buffer_m`).
