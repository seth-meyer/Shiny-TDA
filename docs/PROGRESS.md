# Progress

## Phase checklist
- [x] **Phase 0 — Setup and inventory** (2026-11-11) — Gate 0 passed; answers in `docs/DECISIONS.md` (G0-*)
- [x] **Phase 1 — Canonical panel and geography** (2026-11-11), except the denominator check (blocked, G0-4)
  - [x] panel: 109,242 rows, 3,213 counties × 17 years × 2 indicators, no duplicate keys, 5-char FIPS, balanced
  - [x] EHE list validates (48 + DC + San Juan + 7 states); flags in the panel
  - [x] crosswalk applied; nothing unmapped
  - [x] US nerve: 9,476 edges; agrees with the Census adjacency file on every non-Connecticut pair it lists
  - [x] `national_conus` (3,101 vertices, CT supervertex) and `state:06` (58 + 17 buffer) build; both nerve β = (1, 0)
  - [x] islands: none in either geography; holes: none (Alabama now present, CT is a supervertex)
  - [ ] `reports/denominator_check.md` — written as NOT RUN
- [ ] Phase 2 — Smoothing and noise
- [ ] Phase 3 — Persistence core
- [ ] Phase 4 — Spike report (→ Gate 4)
- [ ] Phase 5 — Panel dynamics
- [ ] Phase 6 — Shiny for Python app
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-11)
- Phase 1 built and tested (23 tests pass). CLI: `tda-panel build-panel`, `tda-panel build-geo`.
- Reports: `reports/adjacency_validation.md` (69 non-contractible pairwise intersections, 124 water-suspect edges),
  `reports/suppression_profile.md`, `reports/fips_crosswalk_log.csv`.
- Phase 2 (smoothing) cannot start without a population denominator.

## Next action
**Seth:** decide the interim denominator. Recommendation: let Claude recover CDC's own 13+ denominator as
`prevalence cases ÷ prevalence rate × 100,000` (`denom_source = atlasplus_implied`), interpolating within county for the
county-years where prevalence is suppressed. Reply "implied denominators: yes" to start Phase 2.

## Open questions for Seth
- Census 13+ denominators (2008–2024) are still wanted for the real denominator check, whatever the interim choice.
- EHE list: one visual check of `Data/reference/ehe_phase1.csv` against the HHS PDF (see `SOURCES.md`).
- Water adjacency: keep the 124 cross-water edges in the main specification (current), or make land-only the default?
- INLA: BYM2 stays unrun unless INLA can be installed on the Mac.
