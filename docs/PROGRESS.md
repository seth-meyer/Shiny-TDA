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
- [ ] Phase 4 — Spike report (→ Gate 4)
- [ ] Phase 5 — Panel dynamics
- [ ] Phase 6 — Shiny for Python app
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-12)
- Phases 0–3 complete. Diagrams in `Data/derived/diagrams/` (8 files). National, diagnoses: about 450 finite H0 classes per
  diagram under global EB, about 320 under local EB.
- First look (2012–2014 pooled, global EB): the national maximum is Reeves County TX, and Borden and Concho Counties TX are in the
  top ten — tiny counties. 48 peaks are zero-count counties. Small-county noise is shaping the diagram; Phase 4 must quantify it.
- INLA is unavailable on the Mac and in Claude's cloud workspace; BYM2 unrun.

## Memo to self — resume here (Phase 4: spike report, then STOP at Gate 4)
1. Test commands. Device shell (no GUDHI; GUDHI tests skip): `~/.venv-tda/bin/python -m pytest -q -p no:cacheprovider`.
   Cloud workspace (GUDHI): stage a tarball of `src tests config pyproject.toml Data/derived/{geo,smoothed,diagrams}` +
   `Data/interim/panel_county_year.parquet`, `pip install gudhi ...`, work under /mnt/user-data/outputs/TDA-EHE, copy results back.
2. `tda-panel spike` -> `reports/spike_prominence_ehe.md` + CSVs + PNG maps. Needs named pooled windows that do not exist yet:
   pre-period 2012–2014 (= w3 ending 2014, exists), selection 2016–2017 (2-year window: add `window=2` or a named-window path in
   `pipeline_smooth`), latest three years 2022–2024 (= w3 ending 2024, exists).
3. Contents per build prompt Phase 4 items 1–6, plus the G0-8 section "Impact of suppression": diagrams with every suppressed count
   at 1 vs at 4, bottleneck distances, share of top-50 peaks/cols by status, pairings that change.
4. Count rank for 2016–17: sum of `cases` with suppressed counts bounded (rank on midpoint; report the bound).
5. Raw-rate comparison (item 4): raw rates have zeros, so log is undefined — use log((y + 0.5)/n) and say so.
6. Present the headline in <= 10 lines and STOP. No app work until Seth says go.

## Next action
**Claude:** Phase 4 step 2 — add the 2016–2017 pooled window and write `tda-panel spike`.

## Open questions for Seth
- `prominence.superlevel_h0` is yours to implement whenever you want; the docstring is the spec, METHODS §2 the derivation.
- BYM2: skip for v1 (recommended), or fit BYM2 in Stan for a few key windows (Stan is reachable; it can also model the 1–4 censoring)?
- METHODS R2 / P2-b: shrink small counties toward the county-mean rate (current) or the pooled national rate?
- Minimum-population rule for peaks? Tiny counties (Reeves, Borden, Concho TX) rank among the most prominent hotspots.
- Vintage 2025 county totals; EHE list visual check; water adjacency default; 1–4 rule vs AtlasPlus technical notes.
