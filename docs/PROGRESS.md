# Progress

## Phase checklist
- [x] **Phase 0 — Setup and inventory** (2026-11-11) — Gate 0 passed; answers in `docs/DECISIONS.md` (G0-*)
- [ ] Phase 1 — Canonical panel and geography — *blocked on reference downloads (below)*
- [ ] Phase 2 — Smoothing and noise
- [ ] Phase 3 — Persistence core
- [ ] Phase 4 — Spike report (→ Gate 4)
- [ ] Phase 5 — Panel dynamics
- [ ] Phase 6 — Shiny for Python app
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-11)
- Gate 0 passed. Raw file is `Data/raw/atlas_all.parquet`, now with Alabama HIV 2008–2024 (342,702 rows; backup kept).
- Approved: interval-censored handling of suppressed HIV counts; CT as supervertex; `hiv_diagnoses` primary.
- Observation status is now a unit-level datapoint (G0-8): tables in `Data/interim/obs_status_*.parquet`, report in
  `reports/suppression_profile.md` (+ PNG). Maps of it wait for the county shapes.
- Not started: Phase 1. It needs reference files that Claude's shell cannot download.

## Next action
**Seth:** download into `Data/reference/` (create the folder): the 2020 TIGER/Line national county shapefile
(`tl_2020_us_county.zip`, ~80 MB), the 2020 1:20m cartographic county file (`cb_2020_us_county_20m.zip`, ~1 MB), and the
Census County Adjacency File (2025 product, text, <1 MB). Then say "Phase 1".

## Open questions for Seth
- Denominators: county population aged ≥13, 2008–2024 (blocks Phase 2 smoothing, not Phase 1 geometry).
- Is `arrow` installed in R? (It was missing from the pasted check.) INLA is not installed — BYM2 stays optional.
- EHE list: OK for Claude to fetch the hiv.gov Phase I jurisdictions page (web fetch, text only) and save it as
  `Data/reference/ehe_phase1.csv` with source and access date?
- Alabama export: the file says 2017–2024 but contains 2008–2024; all years were loaded. Say so if you wanted only 2017–2024.
