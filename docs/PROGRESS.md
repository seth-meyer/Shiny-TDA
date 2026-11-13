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
- [x] **Phase 4 — Spike report** (2026-11-12) — **STOPPED AT GATE 4, waiting for Seth**
  - [x] `tda-panel spike` -> `reports/spike_prominence_ehe.md`, CSVs, maps; 2016–2017 window; suppression-impact and small-county sections
  - [x] BYM2 in Stan for three windows (short runs; robustness only)
  - [x] draft basin-treatment analysis (`reports/draft_basin_treatment.md`)
  - [ ] Seth's Gate 4 decisions
- [ ] Phase 5 — Panel dynamics
- [ ] Phase 6 — Shiny for Python app
- [ ] Phase 7 — Docs and handoff

## Where we left off (2026-11-12)
- Gate 4 reached. Headline: 27–32 of 49 EHE jurisdictions are peaks; 12–16 are in the top 50; metros collapse into one class;
  LA County is 65th/207th by prominence and not a peak in 2022–2024.
- Threats found: (i) cols are suppressed counties in 58–74% of top-50 classes and carry ~70% of the over-time variance of
  prominence for EHE peaks; (ii) for the highest peaks the col is a remote county (DC's col is Jeff Davis County), so the pair is
  not a contiguous-county comparison; (iii) a quarter of top-50 peaks are small counties, the persistent ones probably
  correctional facilities (unverified).
- In the 2012–2014 pairs: 32 EHE peaks, 29 with an untreated col, 0 pairs with only the col treated, 419 untreated pairs.
  Requiring a published col leaves 88 pairs (19 EHE peaks); with peak >= 50k as well, 51 pairs.

## Memo to self — resume here
1. Do NOT start Phase 5 or the app until Seth answers Gate 4.
2. If he keeps fixed pairs: implement `fixed_pairs.py` with the peak rule as a parameter (20k / 50k / expected >= 5) and a
   `col_published` switch; assert the definition window does not overlap 2016–2017; export `pair_panel.parquet`.
3. If he prefers basins: promote `scripts/draft_basin_treatment.py` to a module (watershed assignment), define the outcome
   (basin-pooled rate? peak-minus-basin-rim?), and write the derivation into METHODS before coding.
4. Cloud workspace for GUDHI/Stan: build takes ~8 min (CmdStan 2.36 from GitHub; model must be compiled under /tmp, and long
   runs must be launched with the Bash tool's background mode from a /tmp working directory).
5. Still open: verify the prison-county identification against a facility list; 1–4 rule vs AtlasPlus notes; EHE list visual check.

## Next action
**Seth:** decide the fixed-pair question (keep as specified / require a published col / switch to basins) — see the chat summary of 2026-11-12.

## Open questions for Seth
- Fixed-pair design decision (above). Include the 2-sd rule as a toggle or only as a displayed column?
- App: on hold until the above is decided.
- `prominence.superlevel_h0` is yours to implement; METHODS R2 (prior mean); Vintage 2025 county totals; water adjacency default.
