# Progress

## Phase checklist
- [x] **Phase 0 — Setup and inventory** (2026-11-11) — Gate 0 passed; answers in `docs/DECISIONS.md` (G0-*)
- [x] **Phase 1 — Canonical panel and geography** (2026-11-11)
  - [x] panel: 109,242 rows, 3,213 counties × 17 years × 2 indicators, no duplicate keys, 5-char FIPS, balanced
  - [x] EHE list validates (48 + DC + San Juan + 7 states); flags in the panel
  - [x] crosswalk applied; nothing unmapped
  - [x] US nerve: 9,476 edges; agrees with the Census adjacency file on every non-Connecticut pair it lists
  - [x] `national_conus` (3,101 vertices, CT supervertex) and `state:06` (58 + 17 buffer) build; both nerve β = (1, 0)
  - [x] islands: none in either geography; holes: none (Alabama now present, CT is a supervertex)
  - [x] denominators (G0-4a, option 3) and `reports/denominator_check.md`
- [x] **Phase 2 — Smoothing and noise** (2026-11-12)
  - [x] `docs/METHODS.md` §5: Marshall EB, interval-censored posterior, exact pooled version, censored ML prior, local EB
  - [x] `smoothing.py`, `pipeline_smooth.py`, `noise.py`; CLI `tda-panel smooth`
  - [x] global + local EB, 1- and 3-year windows, both indicators, `national_conus` and `state:06`; no non-finite log
  - [x] `reports/noise_report.md`
  - [ ] `r/smooth_bym2.R` — written, NOT run (INLA unavailable)
- [x] **Phase 3 — Persistence core** (2026-11-12)
  - [x] `filtrations.py`, `persistence.py` (H0 + H1, FIPS mapping, statuses), `pipeline_persist.py`, CLI `persist`
  - [x] `prominence.py` stub + `H0Result`, `merge_tree.py` (feature-flagged); 5 union-find tests skip until Seth implements
  - [x] §7 tests 1–5, 7, 8 pass with GUDHI (13 tests; they skip where GUDHI is not installed)
  - [x] diagrams for both geographies, every year, both EB methods, both windows, both indicators
  - [x] METHODS §2–4 (prominence, invariance, linear response)
- [x] **Phase 4 — Spike report** (2026-11-12) — Gate 4 passed except the app go/no-go
  - [x] `tda-panel spike` -> `reports/spike_prominence_ehe.md`, CSVs, maps; 2016–2017 window; suppression-impact and small-county sections
  - [x] BYM2 in Stan for three windows (short runs; robustness only)
  - [x] draft basin-treatment analysis (`reports/draft_basin_treatment.md`)
  - [x] Seth's Gate 4 decisions (DECISIONS G4-a..c): toggles for small counties, watershed basin snapshots, fixed pairs kept
  - [x] basin snapshots for 2012–2014, 2016–2017, 2018–2019, 2022–2024 (`tda-panel basins`)
- [ ] Phase 5 — Panel dynamics
  - [x] 5a fixed pairs + pair panel with the G4-c mitigations (`tda-panel pairs`), R event-study sketch (not run)
  - [ ] vineyards · distance matrices · parametric bootstrap · nerve-vs-flag and land-only robustness
- [ ] Phase 6 — Shiny for Python app
  - [x] core slice (2026-11-13): `state.py`, `plots.py`, Map ↔ Diagram, Basins, Data & Noise, sidebar, banners, placeholders
        for Vineyard / Distances / Event Study / Merge Tree; 14 tests in `tests/test_app.py`; decisions P6-a..g
  - [x] click-through run by Claude in headless Chrome on a staged copy (both geographies, both directions, all three tabs)
  - [ ] Seth's click-through on the Mac (checklist below)
  - [ ] Methods tab; obs-status transitions view; remaining tabs wait on Phase 5
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-13)
- Phase 6 core slice built and committed. 79 tests pass in the project's shell (2 GUDHI modules skip there).
- Claude can see the app after all: Claude's cloud workspace has Chrome, so the app was run there on a staged copy of
  `Data/derived/` and driven with Playwright. Not yet seen: the app on Seth's Mac, in a real browser, at real speed.
- Maps are tile-free WebGL maps in web-Mercator (P6-a), because Plotly's `geo` maps need `cdn.plot.ly` to draw at all.
- The table highlights the selected class, but the grid does not scroll to it; the line above the table always names it.

## Seth's click-through (`uv sync`, then `uv run shiny run app/app.py`)
1. Map ↔ Diagram opens on national, 2019: coloured map left, lifetime diagram right, table below. No red error boxes.
2. Click an orange diagram point: black ring on the point, red solid outline (peak) and dashed outline (col) on the map,
   the line above the table names the class.
3. Zoom the map (scroll), click a black peak dot or its county: the diagram ring and that line follow. Click a county with
   no dot: a grey note says it is not a peak on display.
4. Click a table row: map and diagram follow.
5. Drag the year slider, then press play: the map recolours without flashing or resetting the zoom; the selection stays.
6. Peak rule → "pop ≥ 50,000": dots, diagram points and table rows drop together. Threshold slider does the same.
7. Toggle "Center f", "Birth–death" (points below the diagonal), "H1", and "EHE overlay".
8. Smoothing → BYM2: yellow banner, window jumps to one that exists, diagram says none is stored. Back to EB.
9. Geography → California: map refits to the state, steps 2–4 work.
10. Basins: four snapshots, four colourings, click a county / dot / row to outline its basin; the peak rule blanks basins.
11. Data & Noise: status map follows the year slider; 2020 shows the regime banner; bars and table fill in.
Report: anything that fails, and whether stepping the year feels fast enough.

## Next action
**Seth:** run the click-through above and report what fails or feels slow.

## Open questions for Seth
- Is web-Mercator acceptable for the maps (P6-a)? Albers is possible by pre-projecting the display polygons; say if you want it.
- Confirm `ehe_start_year: 2020` for the event study (P5-c).
- Run `Rscript r/event_study_fixed_pairs.R` when convenient (needs arrow, dplyr, fixest) and report whether it runs.
- Verify the prison-county identification; 1–4 rule vs AtlasPlus notes; EHE list visual check.
- `prominence.superlevel_h0` is yours; the Merge Tree tab and basin merging wait on it.
