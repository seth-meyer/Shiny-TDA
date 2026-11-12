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
- [ ] Phase 3 — Persistence core
- [ ] Phase 4 — Spike report (→ Gate 4)
- [ ] Phase 5 — Panel dynamics
- [ ] Phase 6 — Shiny for Python app
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-12)
- Phases 0–2 complete; 41 tests pass. Smoothed surfaces `f = log(theta_hat x 1e5)` exist for every vertex, year, window,
  indicator and both EB methods under `Data/derived/smoothed/`.
- Noise: diagnoses, national — 63% of counties expect < 5 cases in a single year, 30% with 3-year pooling (780–1,081 by year).
- Design point surfaced: ML prior mean (≈ 8/100k) is about half the pooled rate (≈ 14.5/100k) — METHODS R2, DECISIONS P2-b.

## Memo to self — resume here (Phase 3: persistence core)
1. GUDHI does not install in the device shell (Linux aarch64). Stage `Data/derived/geo/*` and the smoothed parquet files to the
   cloud workspace (x86-64, `pip install gudhi`) for GUDHI runs, then commit results back; or have Seth run `uv run tda-panel persist`.
2. `filtrations.py`: `f` loader, `to_superlevel` (the ONLY sign flip), `center="median"`, deterministic tie-break by FIPS order.
3. `persistence.py`: GUDHI lower-star of g = −f on the nerve (edges + `in_nerve` triangles), H0 + H1, generating simplices → FIPS,
   `class_id = "H0:" + peak_fips`; add `peak_status` / `col_status` (G0-8). Flag-complex variant for robustness.
4. `prominence.py`: `UNION_FIND_MODE: seth_first` — signature, docstring, `H0Result` dataclass, body raises NotImplementedError.
   `merge_tree.py` behind the feature flag. Use `complexes.betti_numbers` as a second oracle.
5. Tests 1–8 of build prompt §7 (hypothesis property tests on Delaunay graphs; union-find tests skip until Seth implements).
6. Then Phase 4 spike report, including the "impact of suppression" section (suppressed at 1 vs at 4), then STOP at Gate 4.

## Next action
**Claude:** Phase 3 step 2–3 — write `filtrations.py` and `persistence.py` with tests 1–4, running GUDHI in the cloud workspace.

## Open questions for Seth
- METHODS R2 / P2-b: shrink small counties toward the county-mean rate (current, ML) or toward the pooled national rate (Marshall)?
- Vintage 2025 **county** totals would replace flat 2021–2024 values for 379 small counties (not blocking).
- EHE list: one visual check of `Data/reference/ehe_phase1.csv` against the HHS PDF.
- Water adjacency: keep the 124 cross-water edges in the main specification (current), or make land-only the default?
- Confirm the 1–4 suppression rule against the AtlasPlus technical notes.
