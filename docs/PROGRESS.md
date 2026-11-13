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
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-12)
- Phase 5a done: 451 national fixed pairs (32 with an EHE peak), pair panel for annual and 3-year surfaces. 65 tests pass.
- The fixed col is the current col in 11% of annual pair-years (by design; flagged). For EHE pairs the 1-vs-4 suppression bounds
  move fixed-pair prominence by a median 0.04–0.07 log points.
- `NEXT_CHAT_PROMPT.md` (project root) is the hand-off for a fresh chat: the app's core slice.

## Next action
**Seth:** open a new chat with `NEXT_CHAT_PROMPT.md` and the project folder connected. **Claude (new chat):** build the Phase 6
core slice (Map <-> Diagram, Basins, Data & Noise), then stop for Seth's click-through.

## Open questions for Seth
- Confirm `ehe_start_year: 2020` for the event study (P5-c).
- Run `Rscript r/event_study_fixed_pairs.R` when convenient (needs arrow, dplyr, fixest) and report whether it runs.
- Verify the prison-county identification; 1–4 rule vs AtlasPlus notes; EHE list visual check.
- `prominence.superlevel_h0` is yours; the Merge Tree tab and basin merging wait on it.
