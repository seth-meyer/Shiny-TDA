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
  - [x] 5b union-find `superlevel_h0`, merge trees, vineyards (`tda-panel vineyards`, `reports/vineyards.md`), Vineyard tab (2026-11-13)
  - [x] 5c wild cluster bootstrap (`tda-panel wildboot`) and parametric bootstrap (`tda-panel bootstrap`, B = 200) (2026-11-13)
  - [ ] distance matrices · nerve-vs-flag and land-only robustness
- [ ] Phase 6 — Shiny for Python app
  - [x] core slice (2026-11-13): `state.py`, `plots.py`, Map ↔ Diagram, Basins, Data & Noise, sidebar, banners, placeholders
        for Vineyard / Distances / Event Study / Merge Tree; 14 tests in `tests/test_app.py`; decisions P6-a..g
  - [x] click-through run by Claude in headless Chrome on a staged copy (both geographies, both directions, all three tabs)
  - [x] Seth's click-through on the Mac (2026-11-13): 11/11 pass; play interval lengthened, basin definition added
  - [x] Vineyard tab and Event Study tab (2026-11-13)
  - [ ] Merge Tree tab (data exists) · Distances tab (needs Phase 5 distances) · Methods tab · obs-status transitions view
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-13)
- Both bootstraps are done and in the Event Study tab (DECISIONS P5-o..q). The Python regression reproduces fixest exactly.
- Wild bootstrap: prominence pre-trends go from "rejected" to borderline (p 0.05-0.08), still no post effect. f(peak): post
  drop p = 0.010, but pre-trends fail (p < 0.0001), and still fail from 2012 onward (p = 0.008).
- Parametric bootstrap: about two thirds of the sampling variance of a prominence coefficient is count noise and suppression
  at the col; a replicate's H0 diagram is typically 0.46 log points from the point estimate, more than the median prominence.
- The bootstraps were run in Claude's cloud workspace; outputs copied to `Data/derived/`. `wildboot` also runs in the
  project shell (about 15 minutes); `bootstrap` needs GUDHI for the distance column.

## Next action
**Seth:** restart the app, open Event Study (all four views) and read DECISIONS P5-p and P5-q; then answer the question below.

## Open questions for Seth
- **What is the main estimand now?** f(peak) from 2012 fails its pre-trend test even with the bootstrap, so option (b) as
  specified is not defensible as a causal design. Claude's recommendation: stop looking for a specification that passes, and
  write this chapter as (1) a descriptive topology of hotspots (vineyards, basins, noise floor from the parametric bootstrap)
  and (2) an honest null on prominence with the f(peak) decline reported as pre-existing; if a causal estimate is still
  wanted, the next thing to try is a pair-specific linear trend or a synthetic-control style comparison, decided before
  looking at the coefficients.
- Vineyard hop limit (P5-f): keep 2?
- Prison-county reading of small peaks: unverified, parked for a later review.
