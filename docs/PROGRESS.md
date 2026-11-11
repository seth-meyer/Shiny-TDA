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

## Where we left off (2026-11-11, session paused at Seth's request)
- Phases 0–1 complete and committed; 25 tests pass. Panel has 13+ denominators for every non-Alaska county-year
  (option 3, `denom_source` tags); complexes built for `national_conus` and `state:06`.
- Seth added `Data/reference/NA-EST2025-POP.xlsx` for post-2020 population. It has NOT been opened. Its source page is
  national totals, so it probably cannot replace the flat 2021–2024 county values (379 Census-filled counties).
- Nothing from Phase 2 exists yet: no `smoothing.py`, no `noise.py`, no `docs/METHODS.md`.

## Memo to self — resume here
1. Session-start protocol (CLAUDE.md §8). Tests: `~/.venv-tda/bin/python -m pytest -q -p no:cacheprovider` from the project
   root in the device shell (recreate the venv with `uv venv` + `uv pip install` if the VM was reset; GUDHI will not install there).
2. Open `NA-EST2025-POP.xlsx` and report what it contains. If national only: tell Seth, ask for the Vintage 2025 county
   totals file, and leave `denominators.py` unchanged. If it does have county rows: extend `load_census_totals` to 2021–2025,
   rebuild the panel, regenerate `reports/denominator_check.md`, and note the vintage seam at 2020.
3. Ask Seth whether he wants to attempt the interval-censored EB derivation first (he prefers to try, then check).
4. Phase 2, in order: (a) `docs/METHODS.md` — Marshall EB (§3.6) and the censored extension G0-5:
   theta ~ Gamma(a, b) with a = m^2/A, b = m/A; y | theta ~ Poisson(n theta); E[theta | lo <= y <= hi] =
   sum_k w_k (a+k)/(b+n) / sum_k w_k, w_k = NegBin pmf of k; prior moments (m, A) estimated with the censoring respected
   (plain Marshall moments are biased when a third of r_i are censored — decide ML vs EM and say why).
   (b) `smoothing.py`: global + local EB, 1- and 3-year pooling; pooled windows sum cases_lo/cases_hi and pop;
   not_available -> theta = m, imputed = True; carry `obs_status` (G0-8). (c) `noise.py`: expected_count, sd_log_delta,
   count with expected_count < 5, by geography and window. (d) Tests 12–13 plus the censored-posterior tests listed in G0-5.
   (e) CT supervertex: count = sum of the nine planning regions (`Data/interim/ct_planning_regions.parquet`), bounds summed.
   (f) `r/smooth_bym2.R` written but not run (INLA unavailable for Seth's R).
5. Sign-convention reminder for Phase 3: the only flip is `to_superlevel` in `filtrations.py`.

## Next action
**Claude:** open `Data/reference/NA-EST2025-POP.xlsx`, report whether it has county rows, and act per memo step 2.

## Open questions for Seth
- If the 2025 file is national only: can you download the Vintage 2025 **county** totals file?
- Attempt the censored-EB derivation yourself first, or read mine?
- EHE list: one visual check of `Data/reference/ehe_phase1.csv` against the HHS PDF.
- Water adjacency: keep the 124 cross-water edges in the main specification (current), or make land-only the default?
