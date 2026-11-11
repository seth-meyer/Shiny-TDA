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
- [ ] Phase 2 — Smoothing and noise
- [ ] Phase 3 — Persistence core
- [ ] Phase 4 — Spike report (→ Gate 4)
- [ ] Phase 5 — Panel dynamics
- [ ] Phase 6 — Shiny for Python app
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-11)
- Phase 1 complete: panel with 13+ denominators for every non-Alaska county-year, EHE flags, complexes for
  `national_conus` and `state:06`. 25 tests pass.
- Denominators: 78% implied from prevalence, 9% interpolated, 12% Census × state share (379 smallest counties).
- Gate 0 decisions still to implement in Phase 2: interval-censored EB (G0-5), status carried through (G0-8).

## Next action
**Claude:** Phase 2 — write the interval-censored gamma–Poisson derivation into `docs/METHODS.md`, then implement global/local
EB with 1- and 3-year pooling against the hand-worked 3-county test.

## Open questions for Seth
- Vintage 2025 Census county totals would replace the flat 2021–2024 extrapolation for the 379 Census-filled counties.
- Source URL for `co-est2020.csv` (for `SOURCES.md`).
- EHE list: one visual check of `Data/reference/ehe_phase1.csv` against the HHS PDF.
- Water adjacency: keep the 124 cross-water edges in the main specification (current), or make land-only the default?
- Union-find: do you want to attempt the censored-EB derivation yourself before reading METHODS (as with `superlevel_h0`)?
