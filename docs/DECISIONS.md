# Decision log

Dated entries. Never contradict an entry silently: add a new dated entry with the reason.

## 2026-11-11 — seeded from the design conversation (build prompt §2)

| # | Decision | Why |
|---|---|---|
| D1 | Shiny for Python (Core API with modules), not Streamlit, not R Shiny | Linked views (diagram point → counties on the map) fit Shiny's reactive graph; Streamlit reruns the whole script. Python GUDHI exposes generating simplices more richly than R `TDA`. |
| D2 | R does smoothing and econometrics; Python does topology and UI; parquet between them | BYM2/INLA and fixest are Seth's strengths; no reticulate in the deployed app. |
| D3 | Main object: H0 superlevel persistence = topographic prominence of hotspots, plus the merge tree. H1 secondary | Clean interpretation and a clean link to econometrics. |
| D4 | Complex = nerve of closed county polygons; flag complex of queen contiguity reported as alternative | Nerve lemma: the filtration is homotopy-equivalent to the actual map regions. |
| D5 | Function = log of a smoothed rate (EB default, BYM2 optional), 1- or 3-year pooling. Never raw rates | Small-area Poisson noise makes raw-rate diagrams mostly noise. |
| D6 | Lifetime-based summaries or year-centered values; landscapes/Betti curves only after centering | Persistence is invariant to year fixed effects in logs; landscapes and Betti curves are not. |
| D7 | No Takens/delay embeddings | ~15 annual observations per county; diagnoses don't oscillate. |
| D8 | Fixed-pair design: pairs defined in a pre-period window disjoint from EHE selection years (2016–2017), tracked forward | EHE counties were selected on high 2016–17 burden; naive flattening is regression to the mean. |
| D9 | 2020 is its own regime | COVID testing disruption coincides with EHE start and varies over space. |
| D10 | Suppressed/missing counties are imputed from the posterior, never dropped; missing states handled explicitly | Deleting a vertex changes the topology. |
| D11 | State-level analyses use a buffer ring of out-of-state neighbors | Boundary hotspots need not appear as homology classes. |
| D12 | First milestone is the spike report (Phase 4), not the app | Do EHE counties (selected on counts) line up with prominence peaks (computed on rates)? |

## 2026-11-11 — Phase 0 (Claude)

- **P0-a (made):** Phase 0 created nothing under `data/`. Reason: on Seth's case-insensitive macOS volume `Data/` (raw, read-only)
  and `data/` (outputs) are the same directory. Resolution pending Gate 0 Q1.
- **P0-b (made):** Virtualenvs are not kept in the project folder; `uv.lock` is committed instead. Reason: Claude's shell is a
  Linux VM, Seth's machine is macOS — a shared `.venv` would be wrong on one of them.
- **P0-c (proposed, not adopted):** treat "Data suppressed" HIV counts as interval-censored `y ∈ {1,…,4}` instead of the §3.6 rule
  `C_i = 0 ⇒ θ̂_i = m`. See `docs/GATE0.md` Q5. Changes §3.6; needs Seth's sign-off.

## 2026-11-11 — Gate 0 answers (Seth)

- **G0-1 Layout.** Seth moved the raw file to `Data/raw/atlas_all.parquet`. `ATLASPLUS_DIR = Data/raw`. Outputs go in
  `Data/{reference,interim,derived}` — the on-disk directory is spelled `Data` (macOS treats `data/` as the same path; git inside
  Claude's Linux shell does not, so `.gitignore` and code use the `Data/` spelling).
- **P0-d Alabama HIV added to the raw parquet — a one-time, explicitly authorized exception to ground rule 1.**
  Source: `Data/raw/AP AL HIV 2017-2024.csv` (AtlasPlus export printed 2026-11-11; ages ≥13, all races, both sexes, all transmission
  categories). Script: `scripts/add_alabama_hiv.py`. Added 2,278 rows = 67 counties × 17 years × 2 indicators, appended after the
  original 340,424 rows, which are unchanged (verified by frame equality). Backup of the original:
  `Data/raw/backup/atlas_all.parquet.pre-alabama.bak` (md5 2719f51c5a1e649193b967430de1649b).
  **Note:** the file name and Seth's message say 2017–2024, but the export contains 2008–2024. All 17 years were loaded, to match
  every other state and because the D8 pre-period (2012–2014) needs them. To restrict to 2017–2024 instead: restore the backup
  and re-run with a year filter.
- **G0-3 Connecticut.** Agreed: `include_ct: false` for the panel and event study; in the complex CT is a supervertex whose
  count is the sum of the nine planning regions. (Refines D10.)
- **G0-4 Denominators.** Not available yet. Flagged; blocks `pop`, `rate_recomputed`, the denominator check, and EB smoothing
  (Phase 2). Phase 1 geography/complex work does not depend on it. 2008–2009 need the 2000–2010 intercensal series.
- **G0-5 Suppression (changes §3.6; adopts P0-c).** "Data suppressed" HIV counts are interval-censored `y ∈ {1,…,4}`;
  `θ̂_i = E[θ_i | 1 ≤ y_i ≤ 4]` under the gamma–Poisson model, prior moments estimated respecting the censoring, pooled windows
  sum the bounds. "Data not available" keeps `θ̂ = m`. Alaska is the exception (publishes no zeros) — moot while `ak` is out.
  The 1–4 rule must still be confirmed against AtlasPlus technical notes before Phase 2. Derivation goes in `docs/METHODS.md`;
  add tests: censored posterior mean lies in `(0, ∞)`, exceeds the uncensored-zero posterior mean, and reduces to §3.6 when uncensored.
- **G0-6 Primary indicator.** `hiv_diagnoses`; `hiv_prevalence` as the low-noise robustness surface. STIs out of v1.
- **G0-7 R.** `sf`, `spdep`, `fixest` installed; **INLA not installed** → BYM2 stays optional and unrun (install line is in
  build prompt §3.6). `arrow` was not in the pasted result — unconfirmed; R cannot read the parquet exchange files without it.

## 2026-11-11 — G0-8 Observation status is a unit-level datapoint (Seth)

Suppression is data, not a nuisance flag. Every county-year-indicator carries `obs_status ∈ {positive, zero, suppressed,
not_available}` plus `cases_lo`/`cases_hi`, `prev_status`, `status_changed`, `run_length`
(`src/tda_panel/suppression.py`; tables `Data/interim/obs_status_county_year.parquet` and `..._county_profile.parquet`;
report `reports/suppression_profile.md`). Consequences for later phases — these extend the build prompt:
- **§4.2 panel:** add `obs_status`, `cases_lo`, `cases_hi` (the boolean `suppressed` stays, derived from `obs_status`).
- **Phase 2 smoothed tables:** carry `obs_status`; report shrinkage and posterior SD by status.
- **Phase 3 diagrams / merge trees:** add `peak_status`, `col_status` for every H0 class (and for fixed pairs, per year).
- **Phase 4 spike report, new section "Impact of suppression":** diagrams recomputed with every suppressed count set to its
  lower bound (1) and to its upper bound (4); bottleneck distance between the two and to the posterior-mean diagram; share of
  top-50 peaks/cols that are suppressed; which pairings change.
- **Phase 6 app:** `obs_status` map layer with the year slider (spread over time), status-transition view, and status shown in
  diagram-point tooltips for peak and col.
This complements G0-5 (interval-censored estimation); it does not replace it.

## 2026-11-11 — Phase 1 (Claude; flag any you disagree with)

- **P1-a Panel scope.** The canonical panel holds `hiv_diagnoses` and `hiv_prevalence` only (G0-6). STIs stay in the raw file.
- **P1-b Crosswalk.** `Data/reference/fips_crosswalk.csv` adds an `action` column to the §4.3 schema
  (`recode | retire_split | already_applied_upstream`). 02261 (Valdez-Cordova) is retired without splitting: its 34 HIV rows
  carry no published count. The code raises if a retired code ever carries a published count, or if any FIPS is unmapped.
- **P1-c Geography directories.** Derived geography lives in `Data/derived/geo/<geo_id>/` (the §5 layout; §3.1 says `complex/`).
  `state:06` is stored as `state_06` (a colon is not a safe directory name). `_us/` caches the nerve of all 3,221 counties.
- **P1-d Supervertex id.** Connecticut's supervertex has `fips = "09000"`, `is_supervertex = True`, `member_fips` = its 8 counties.
  The complex is the image of the nerve under the map collapsing those 8 vertices (degenerate simplices dropped).
- **P1-e Buffer enclaves (extends D11).** A state buffer ring also includes any outside county all of whose neighbours are
  already in the geography. Without this, Storey County NV (surrounded by Washoe, Lyon and Carson City, none of which it needs
  to touch California) left a structural hole in `state:06`: β1 = 1 from the buffer's shape, not from data.
- **P1-f Water adjacency.** 124 nerve edges join counties whose clipped polygons are > 2 km apart (e.g. Milwaukee WI – Ottawa MI
  across Lake Michigan). Kept, per §3.2. They can serve as cols/merge paths; the land-only robustness run is Phase 5.
- **P1-g Betti numbers without GUDHI.** `complexes.betti_numbers` (GF(2) column reduction) is used for structural checks and
  will serve as a second oracle for GUDHI in Phase 3.
- **P1-h GUDHI platform.** GUDHI 3.13 has no Linux-aarch64 wheel, and Claude's shell on Seth's machine is Linux-aarch64. It
  installs normally on macOS (`uv sync`). Claude runs GUDHI-dependent steps in its cloud workspace (x86-64) on staged copies;
  GUDHI-dependent tests use `pytest.importorskip("gudhi")`.
- **P1-i EHE list source.** See `Data/reference/SOURCES.md`: PDF for 47 counties + DC + San Juan + 7 states; archived HIV.gov page
  for the Massachusetts entry the PDF text layer drops.
- **G0-7 update (Seth).** INLA is not available for Seth's R version; `arrow` is installed. Claude cannot install R or INLA on
  the Mac (its shell is a sandboxed Linux VM). BYM2 remains optional and unrun; EB is the smoothing default.

## 2026-11-11 — G0-4a Denominators: "option 3" (Seth)

13+ denominators come from two sources, both preserved, every row tagged in `denom_source`
(`src/tda_panel/denominators.py`; check in `reports/denominator_check.md`):
1. `atlasplus_implied` — CDC's own denominator recovered as prevalence cases ÷ prevalence rate × 100,000 (78% of county-years).
2. `atlasplus_implied_interp` — same county, log-linear between implied years, flat beyond them (9%).
3. `census_x_state_share` / `_flat` — the 379 non-Alaska counties whose prevalence is never published: Census Vintage 2020
   total population (`co-est2020.csv`, supplied by Seth) × the state's median 13+ share; 2010/2020 held flat outside the file's
   range (12%). `pop_total_census` is carried as its own column wherever the Census file has the county-year.
Validation: with implied denominators the recomputed diagnosis rate matches the published one within 1% in every county-year
whose published rate is ≥ 10; all 298 larger deviations are one-decimal rounding of rates below 10.
Rejected: Census totals alone (2010–2020 only, wrong age base: rates 16% low, cross-section distorted by age structure).
Open: a Vintage 2025 county file would replace the flat extrapolation; Alaska has no denominator (no published prevalence).

## 2026-11-12 — G0-4b Census base vintage (Seth)

The Census base stays **Vintage 2020** (`co-est2020.csv`, 2010–2020). `NA-EST2025-POP.xlsx` is national-only and unused.
Where to update later: the note at the top of `src/tda_panel/denominators.py` and `paths.denominators_extra` in
`config/project.yaml` (add a later-vintage county totals file; 2021+ `census_x_state_share_flat` rows then become real).

## 2026-11-12 — Phase 2 (Claude wrote the derivation at Seth's request; flag any you disagree with)

- **P2-a Estimator.** Posterior under the gamma–Poisson model with interval-censored cells, exact for pooled windows via the
  convolution weights of METHODS (EB-5). With no censoring it equals Marshall's `m + C(r − m)` (tested on the real artifacts).
- **P2-b Prior.** Censored marginal ML (METHODS EB-6) is the default. Marshall's moments (§3.6) remain as `prior="marshall"` and
  for the local neighbourhood step. Consequence: the global prior mean is ≈ 8 per 100k for diagnoses, not the pooled ≈ 14.5,
  because the likelihood weights counties rather than people (METHODS R2). This changes where small counties are shrunk to.
- **P2-c `expected_count`.** Uses the pooled rate (`m_pooled`), as §3.6 intends, not the prior mean.
- **P2-d Local EB.** Neighbourhood Marshall moments with censored neighbours at their conditional expectation under the global
  fit; units whose neighbourhood has no cases fall back to the global prior (`local_fallback`).
- **P2-e Pooling windows are trailing**, labelled by their last year (`window_start` stored). 3-year windows exist for 2010–2024.
- **P2-f Connecticut supervertex cells** are the nine planning regions per year; region 13+ population is implied from prevalence
  for 2020–2024 and Census CT total × CT 13+ share (0.864) × region share before that.
- **P2-g File naming.** `Data/derived/smoothed/smoothed_<method>_w<window>_<geo>.parquet` (geography appended to the §5 name),
  plus `priors_w<window>_<geo>.parquet`.
- **P2-h `f` is the log of the posterior mean**, not the posterior mean of the log (METHODS R1); `theta_sd` is stored.

## 2026-11-12 — Phase 3 (Claude; flag any you disagree with)

- **P3-a Tie-breaking by exact ranks (changes §3.1's suggestion).** Vertices enter in the order of `filtrations.entry_rank`
  (by f descending, then lower vertex index = lower FIPS). GUDHI is fed these integer ranks; birth/death values are read from f
  itself. The "f + ε·rank" alternative was implemented first and failed a property test: values closer than ε were reordered and
  produced negative persistence.
- **P3-b Sign flips.** Exactly two functions touch a sign, both in `filtrations.py`: `sublevel_function` (g = −f) and
  `to_superlevel`. `persistence.py` asserts persistence ≥ 0 before returning.
- **P3-c Trivial pairs are dropped.** GUDHI's lower-star pairs in which a simplex is paired with a coface determined by the same
  vertex (every non-maximum vertex has one) are not classes of f and are not stored. Tie-induced zero-persistence pairs between
  two different vertices are stored and flagged `zero_persistence`.
- **P3-d H1 class ids** use the generating simplices (`H1:<birth edge>><death triangle>`); the vertex-based id of §5 is not unique.
- **P3-e Extra diagram columns:** `f_median` (for centering), `zero_persistence`, `birth_is_buffer`, `birth_status`,
  `death_status` (G0-8: status of peak/col), `complex`. Files: `Data/derived/diagrams/diagrams_<geo>_<smooth>_w<window>.parquet`.
- **P3-f Union-find.** `prominence.superlevel_h0` raises NotImplementedError (seth_first). Its five tests skip. The suite was
  checked to be satisfiable against a private reference implementation that is not in the repository.
- **P3-g GUDHI runs.** Diagrams were computed in Claude's cloud workspace (GUDHI 3.13, x86-64) from staged copies of
  `Data/derived/{geo,smoothed}` and copied back. On the Mac: `uv run tda-panel persist` (≈ 15 s).
- **G0-7 update.** INLA cannot be installed in Claude's cloud workspace either: its download host is refused by the workspace's
  network policy, and INLA is not on conda-forge. BYM2 remains unrun.

## 2026-11-12 — Phase 4 (Claude; Gate 4 is open — nothing below is approved yet)

- **P4-a BYM2 in Stan (Seth's instruction).** `stan/bym2_censored.stan` + `src/tda_panel/bym2_stan.py`: BYM2 Poisson model with
  cell-level interval censoring (log-sum of pmf terms for suppressed cells). Fitted with CmdStan 2.36 in Claude's cloud workspace
  for three windows × two geographies (`smoothed_bym2_w{2,3}_<geo>.parquet`; diagnostics in `reports/spike/bym2_diagnostics.csv`).
  National fits: 2 chains × 200 warmup + 200 draws, max treedepth 9; no divergences; R-hat 1.05–1.10 for sigma/rho, ≤ 1.06 for
  rates. NOT converged to publication standard: robustness surface only. `r/smooth_bym2.R` (INLA) remains unrun.
- **P4-b Two-year window.** `pooling_windows: [1, 2, 3]`; the EHE selection window is w2 ending 2017.
- **P4-c Spike report** `reports/spike_prominence_ehe.md` (generated by `tda-panel spike`) with a hand-written, dated findings note
  (`reports/spike_findings_note.md`) inserted at the top; CSVs in `reports/spike/`, maps `reports/spike_map_*.png`.
- **P4-d Raw-rate comparison** uses log((y + 0.5)/n) with suppressed counts at 2.5 (the log of a zero rate is undefined).
- **P4-e "Dominating peak"** (highest county reachable without descending below one's own level) stands in for the merge-tree
  parent of non-peak counties until `superlevel_h0` exists. It is not a catchment partition (see P4-f).
- **P4-f Draft: basin treatment intensity** (`scripts/draft_basin_treatment.py`, `reports/draft_basin_treatment.md`). Two
  assignments computed: steepest-ascent watershed (a partition into ≈ 450 basins) and dominating peak (1,674 counties fall to the
  global maximum in 2016–2017, so it is unusable as a basin definition — a correction to the extension Claude proposed).
- **Pending Seth (Gate 4):** small-county rule (toggle among peak pop ≥ 20k, ≥ 50k, expected ≥ 5 requested; 2-sd rule undecided);
  fixed-pair design vs published-col restriction; app go/no-go on hold.

## 2026-11-12 — Gate 4 decisions (Seth)

- **G4-a Small-county rule = display toggles, not deletion.** Classes and basins can be toggled by peak 13+ population ≥ 20,000,
  ≥ 50,000, or peak expected count ≥ 5 (`peak_rules` in config). Nothing is removed from the stored diagrams or the complex.
  The 2-sd score (`z` = prominence ÷ posterior sd of f(peak) − f(col)) is **not** a filter; it is shown as a tooltip/column.
  *Accepted:* no screen against classes whose prominence is within noise because the col is noisy — 55–72% of the classes that
  pass a size rule have z < 2. *Reason:* z changes every year and depends on the smoothing model, so it would make the class set
  unstable; the expected-count toggle already removes nearly every class z would remove on the peak side.
- **G4-b Basins = steepest-ascent watershed snapshots** for 2012–2014, 2016–2017, 2018–2019 and 2022–2024
  (`src/tda_panel/basins.py`, `tda-panel basins`, `Data/derived/basins/`, `reports/basin_snapshots.md`). They are descriptive
  units for exploring how hotspots are organised over time. The dominating-peak assignment is rejected as a basin definition.
  *Accepted:* basins move (only ≈ 35% of counties, ≈ 65% of population, keep the same basin peak between consecutive snapshots;
  ≈ 40–45% of peaks recur); every local maximum seeds a basin, including zero-count artifacts (21–48 per snapshot) and small
  counties (≈ 205 basins have a peak under 20,000); no basin-level outcome or estimand is defined; treated share is descriptive.
- **G4-c The fixed-pair design is kept as specified (D8); the published-col restriction is rejected.**
  *Reason (Seth):* unwilling to give up 13 of the 32 EHE peaks (DC, Orleans, Fulton, Cook, Wayne, Marion among them); the basin
  snapshots are where structure over time is explored and explained.
  *Trade-offs accepted with this decision:*
  1. **Unmeasured cols.** Only 88 of the 451 pre-period pairs have a col with published counts; the typical col is suppressed in
     35% of years. Its value is an interval-censored posterior, not a measurement.
  2. **The col drives the outcome.** For EHE peaks the col carries a median 72% of the over-time variance of prominence
     (58% under the rejected restriction). A suppressed col moves ≈ 0.39 log points between windows versus ≈ 0.21 for a published one.
     Status changes at the col (zero ↔ suppressed ↔ published) will show up as changes in prominence.
  3. **Bound sensitivity.** Moving suppressed counts from 1 to 4 changes the col of 40–44 of the top-50 peaks and moves prominence
     by a median ≈ 0.7 log points, more than the median prominence (≈ 0.4).
  4. **Not a border-pair design.** For the highest peaks the col is a remote county (DC–Jeff Davis, San Francisco–Armstrong,
     Fulton–Hale). The estimand is "peak relative to its saddle toward higher ground", not "treated county relative to a neighbour".
     The Dube–Lester–Reich reading of §3.5 holds only for pairs whose col is nearby.
  5. **Selection on the col** by the topology remains (the col is by construction a low point).
  6. **Identification** comes from 29 pairs with a treated peak and an untreated col (3 with both treated) against 419 pairs with
     neither; no pair has only the col treated.
  7. **Small-county and institutional peaks stay in** (toggled, not removed); the prison-county reading is unverified.
  *Mitigations to build in Phase 5 (required, since the restriction was declined):* carry `col_status` and `peak_status` per
  pair-year in `pair_panel`; report every event-study estimate three ways — posterior-mean surface, all suppressed counts at 1,
  all at 4; a `col_published` indicator so the rejected restriction can be run as a robustness check without redefining pairs;
  peak–col graph distance per pair; parametric bootstrap of pair prominence (already in the Phase 5 plan).

## 2026-11-12 — Phase 5a: fixed pairs and pair panel (Claude; flag any you disagree with)

- **P5-a Definition.** Pairs = finite, non-zero-persistence H0 classes of the global-EB diagram for the 3-year window ending 2014
  (2012–2014), peak not in a buffer. 451 national pairs (32 with an EHE peak), 6 for `state:06`. `tda-panel pairs`.
- **P5-b Panel.** `pair_panel_<geo>.parquet` holds every pair in every year for annual surfaces (window 1, 2008–2024) and trailing
  3-year surfaces (window 3, 2010–2024). Extra columns beyond §5: `peak_status`, `col_status`, `col_published`,
  `peak_is_still_a_peak`, `prominence_sup1`, `prominence_sup4`, `treat_diff`, `D_*_any`, `window_straddles_start`, `window`.
- **P5-c Treatment timing.** `ehe_start_year: 2020` (config): `post = year >= 2020`, `event_time = year − 2020`. Seth to confirm;
  2020 is also the COVID regime, so the event study drops it by default and 2021 is the first usable post year.
- **P5-d Facts to keep in view.** The fixed col is the current col in only 11% of annual pair-years (14% for EHE peaks; 26% on
  3-year surfaces) — expected under D8, flagged by `pairing_holds`. EHE peaks remain peaks in 88–91% of years. For EHE pairs the
  1-vs-4 suppression bounds move fixed-pair prominence by a median of only 0.04–0.07 log points: much smaller than the 0.7 seen in
  the spike report, because there the col itself changed; here it is held fixed. Peak–col graph distance: 11 of 32 EHE pairs
  are adjacent; DC–Jeff Davis is 52 steps, Orleans–Louisa 30, San Francisco–Armstrong 17.
- **P5-e R sketch** `r/event_study_fixed_pairs.R` written, not run.

## 2026-11-13 — Phase 6 core slice (Claude; flag any you disagree with)

- **P6-a Maps are WebGL maps on a blank background** (`go.Choroplethmap`, `layout.map.style = "white-bg"`), not Plotly's SVG `geo`
  subplot. *Reason:* a `geo` subplot downloads its base layer from `cdn.plot.ly` at draw time and draws nothing when that fails
  (seen in testing), so the app would have needed the network; and 3,101 SVG polygons pan and zoom poorly, which matters
  because selecting a peak means clicking a small county. *Accepted:* the projection is web-Mercator rather than Albers (areas
  in the north look larger; nothing is computed from the display geometry), and map line traces have no dash style, so the
  dashed col outline is built by cutting the outline into pieces (`plots.dashed_xy`).
- **P6-b One base map per tab and geography; everything else is a restyle** of the live `FigureWidget` (`modules/_map.py`).
  The GeoJSON is sent once per tab; a year change sends z, tooltips and colour settings only.
- **P6-c Selection is one `reactive.value` per tab** (`class_id` on Map ↔ Diagram, basin peak FIPS on Basins), written by the
  diagram, the map (county fill or peak marker) and the table, read by all three. It survives a year change, so a peak can be
  followed across years; it is cleared when the geography changes.
- **P6-d Centering uses the diagram's own median** (the year's median of f over the geography's counties, buffer excluded), so
  the map's zero and the diagram's zero are the same number. For `state:06` this differs from the median over all 75 vertices.
- **P6-e H1 selection** outlines the edge that creates the loop (solid) and the triangle that fills it (dashed). County clicks
  select H0 peaks only.
- **P6-f County names carry the state** ("Lincoln County, TN") in the app only; stored tables are unchanged.
- **P6-g Basins tab is independent of the sidebar's window/year** (it has its own snapshot selector) and uses the sidebar's
  geography, smoothing, peak rule and EHE overlay. The peak rule blanks hidden basins; it never reassigns their counties.

## 2026-11-13 — Seth's answers after the Phase 6 click-through

- **Click-through passed on the Mac**, all 11 steps. Two requests, both done: year play interval lengthened (1.8 s → 3 s) because
  stepping was slightly choppy; the Basins tab now states how a basin is defined.
- **P6-a confirmed:** web-Mercator maps are acceptable.
- **P5-c confirmed:** `ehe_start_year: 2020`.
- **Suppression rule confirmed:** suppressed HIV counts are 1–4 per the AtlasPlus notes (Gate 0 rule stands).
- **EHE list:** visual check passed.
- **Prison-county reading of small peaks:** not verified and not a priority. It stays an open note for a later review; nothing in
  the code or the text may assert it.
- **`r/event_study_fixed_pairs.R` runs** (annual surfaces, 2020 dropped, ref = 2019). Output saved as
  `reports/event_study_fixed_pairs_w1.txt`. First reading, not a result: no post-period coefficient is distinguishable from
  zero at 5% in any of the five specifications; pre-period coefficients of the same size are individually significant
  (k = −7, −2 in the main spec; four of eleven in the adjacent-pair spec), so parallel pre-trends are not supported as it stands.

## 2026-11-13 — Union-find, merge trees, vineyards, event-study script (Claude, at Seth's request; flag any you disagree with)

- **`UNION_FIND_MODE: claude_implements`** (Seth). `prominence.superlevel_h0` is implemented: union by size with path
  compression, the eldest peak kept at the root, exact tie-break by `filtrations.entry_rank`. It passes the five GUDHI
  property tests, and `vineyards.merge_trees` asserts that its (peak, col) pairs equal the stored GUDHI diagram in every
  geography, EB method, window, indicator and year. The stored diagrams still come from GUDHI.
- **P5-f Vineyard matching.** Identity first (same peak county). Leftovers: exact optimal partial matching on centered
  (birth, death), ground metric L-infinity, diagonal at persistence / 2, **allowed only between peaks at most 2 steps apart
  in the county graph**. The hop limit is an addition to the build prompt: without it the matching links peaks in different
  regions that happen to have similar values, and "peak shift" would mean nothing. 2 is a choice, not an estimate.
- **P5-g Events.** One per class-year, by precedence peak_shift > col_switch > parent_switch > none; `col_changed` and
  `parent_changed` are kept as separate columns. A `death` row is written in the year after a vine's last year. First year
  of a series: `none`. `vine_id = <first class_id>@<first year>`. H0 only; zero-persistence and buffer-peak classes excluded.
- **P5-h What the vineyards show (national, global EB, HIV diagnoses).** Annual surfaces: 44% of class-years continue with
  the same peak, 28% by a peak shift, 28% are births; among same-peak links the col changes in 69%. Three-year windows: 70%,
  13%, 17%; col changes in 56%. Median vine length on annual surfaces is 2 years; 71 vines last all 17 years, 28 of them
  with an EHE county peak. Pairing changes are the norm, not the exception, which is the quantitative case for the fixed-pair
  design and against reading year-to-year prominence of a moving pair.
- **P5-i Merge trees** are written for every surface (`Data/derived/merge_trees/`); `features.merge_tree: true`.
- **P5-j Event-study script** now also runs f(peak) and f(col) as separate outcomes (their difference is the prominence
  coefficient exactly), joint Wald tests of pre and post coefficients, treated-pair and treated-cluster counts, and writes
  `Data/derived/event_study/event_study_{coefs,tests}_<geo>_w<W>.parquet`. Not run by Claude.
- **App:** table clicks are read from the raw browser input (`_map.clicked_rows`), because `table.cell_selection()` is
  re-issued with the old row number when a table's data changes; that could silently move the selection to another class.

## 2026-11-13 — Event study, first complete run (Seth ran it; Claude's reading)

Annual surfaces, national, 451 fixed pairs, 29 treated pairs in 18 states, 2020 dropped, reference 2019, CRSE by state of the peak.
Files: `Data/derived/event_study/event_study_{coefs,tests}_national_conus_w1.parquet`. Joint Wald tests (pre: 11 df; post: 4 df):

| spec | pre F | pre p | post F | post p |
|---|---|---|---|---|
| prominence (main) | 4.40 | 0.0002 | 0.90 | 0.47 |
| suppressed = 1 | 4.74 | 0.0001 | 0.86 | 0.49 |
| suppressed = 4 | 4.11 | 0.0003 | 0.82 | 0.52 |
| col published (88 pairs, 16 treated, 10 states) | 1.19 | 0.34 | 0.73 | 0.58 |
| adjacent pairs (296 pairs, 9 treated, 8 states) | 7.82 | <0.0001 | 1.05 | 0.39 |
| f(peak) only | 12.30 | <0.0001 | 5.08 | 0.0018 |
| f(col) only | 3.30 | 0.0021 | 0.81 | 0.52 |

- **P5-k Prominence: no detectable post-2020 effect, and parallel pre-trends are rejected** in the main specification and under
  both suppression bounds. The identity beta(prominence) = beta(f_peak) - beta(f_col) holds to 4e-15.
- **P5-l The signal is on the peak side, the noise on the col side.** f(peak): post coefficients -0.08 to -0.17, jointly
  significant, but pre-trends fail badly, driven by 2008-2011 (+0.21 to +0.30); 2012-2018 are near zero. f(col): no post
  effect, wide intervals. Subtracting f(col) adds its noise to the outcome without adding identifying variation.
- **P5-m The col-published sample is the only one that passes the pre-trend test**, with 16 treated pairs in 10 states: weak
  evidence either way (low power), but it is the restriction rejected in G4-c, and this is what it buys.
- None of this is a result: plain CRSE with 18 treated clusters, no wild bootstrap, regression to the mean not addressed.
- **App:** Event Study tab built from these files (three views: suppression bounds, peak/col split, restricted samples).

## 2026-11-13 — Direction after the first event study (Seth: option c)

- **P5-n f(peak) with the pre-period from 2012 becomes the working main outcome; fixed-pair prominence stays as the descriptive
  topological object and keeps its own inference track.** *Reason:* prominence = f(peak) - f(col) and the col side is noise
  (P5-l). *Cost, to be stated wherever this is reported:* 2012 was chosen after seeing that 2008-2011 fail pre-trends, so the
  restricted run's pre-trend test is not a test; the full-period f(peak) run is always shown beside it. f(peak) on peak
  counties is an ordinary county DiD on a selected sample: what is topological about it is only which counties are in it.
  Specs `f_peak_2012` and `prom_2012` added to the R script (`PRE_START <- 2012L`); app view "f(peak) as the outcome".
- **Order of work (option c):** (1) the 2012 specifications; (2) inference for both tracks: wild cluster bootstrap in R, then
  the Phase 5 parametric bootstrap of pair prominence.

## 2026-11-13 — Inference: wild cluster bootstrap and parametric bootstrap (Claude, at Seth's request; flag any you disagree with)

- **P5-o The bootstraps are in Python, not R** (a departure from D2 for this step only). *Reason:* `fwildclusterboot` does not
  install for Seth's R, and Claude cannot run R, so a hand-written R bootstrap would have gone out untested. `inference.fit`
  re-estimates the event study by the within transformation; `check_against_r` asserts that every coefficient equals fixest's
  to 1e-8 and every standard error to 1e-6 (they agree to 1e-13 and exactly), so the bootstrap runs on a regression known to be
  the same one. The R script remains the source of the point estimates.
- **P5-p Wild cluster restricted bootstrap** (`tda-panel wildboot`): Rademacher weights by state of the peak (47 clusters),
  null imposed, studentised Wald statistic, 9,999 draws for the joint tests and 1,999 per single coefficient, seeded.
  Joint tests, analytic p -> wild p:

  | spec | pre | post |
  |---|---|---|
  | prominence (main) | 0.0002 -> 0.081 | 0.47 -> 0.59 |
  | suppressed = 1 | 0.0001 -> 0.074 | 0.49 -> 0.62 |
  | suppressed = 4 | 0.0003 -> 0.051 | 0.52 -> 0.60 |
  | col published | 0.34 -> 0.87 | 0.58 -> 0.80 |
  | adjacent pairs | <0.0001 -> 0.26 | 0.39 -> 0.62 |
  | f(peak) | <0.0001 -> <0.0001 | 0.0018 -> 0.0098 |
  | f(col) | 0.0021 -> 0.22 | 0.52 -> 0.65 |
  | f(peak), 2012 onward | 0.0003 -> 0.0082 | 0.0018 -> 0.0095 |
  | prominence, 2012 onward | 0.0008 -> 0.027 | 0.47 -> 0.58 |

  *Reading.* The analytic pre-trend rejections for prominence were largely an artefact of few treated clusters: with the
  bootstrap they are borderline (0.05-0.08), and there is still no post effect. f(peak) is unchanged in substance: a post-2020
  drop (p = 0.010) on top of pre-trends that fail (p < 0.0001), and **restricting to 2012 onward does not repair them
  (p = 0.008)**. P5-n's working outcome therefore does not pass its own diagnostic. In a saturated event study, dropping early
  years cannot change the remaining coefficients (the post F is identical, 5.08); it only changes which ones are tested.
- **P5-q Parametric bootstrap** (`tda-panel bootstrap`, B = 200, seed 20261111, annual global-EB surface, national): draw
  y* ~ Poisson(n x theta_hat) per available cell, re-apply the 1-4 publication rule to the draw, re-smooth (prior re-estimated),
  H0 by union-find. Files in `Data/derived/bootstrap/`; replicates cached in `Data/interim/bootstrap_cache/` so a run resumes.
  Findings: median bootstrap sd of fixed-pair prominence 0.42 (EHE pairs 0.29); for EHE pairs sd of f(peak) 0.06 against
  sd of f(col) 0.28; the fixed pairing holds in 7% of replicate pair-years (EHE 12%), EHE peaks remain peaks in 88%; median
  bottleneck distance of a replicate's H0 diagram to the point estimate 0.46 log points (5-95%: 0.35-0.72), larger than the
  median prominence (about 0.4). Count noise alone moves an event-study coefficient by about 0.083 (prominence), 0.029
  (f(peak)), 0.079 (f(col)), against a median clustered se of 0.099 for prominence: roughly two thirds of that coefficient's
  sampling variance is Poisson noise and suppression at the col.
  *Limits:* it resamples around the already-shrunken surface and re-smooths, so replicate means are not centred on the point
  estimates (use the spreads, not the means); it carries no uncertainty beyond count noise.
- GUDHI call convention: `bottleneck_distance` needs points above the diagonal, so the stored (birth, death) columns are
  swapped for the call (a reflection; no value is negated). Passing them unswapped returns 0.

## 2026-11-13 — Phases 5, 6 and 7 closed (Claude, at Seth's request; flag any you disagree with)

- Seth: **P5-p and P5-q accepted.** The chapter is to be written as a descriptive topology of hotspots with an honest null
  on prominence (`Guides/05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md`).
- **P5-r Distances** (`tda-panel distances`, needs GUDHI): year x year, H0 and H1, bottleneck and 2-Wasserstein (L-infinity
  ground metric) between finite classes in centered coordinates; the essential H0 class compared separately
  (`essential_shift`). Stored for a <= b only. **State x state distances are not computed:** one state exists. National,
  annual, H0: median bottleneck between consecutive years 0.39 against a count-noise floor of 0.46; 13 of 16 steps are at or
  below the floor.
- **P5-s Robustness to the complex** (same command): flag complex instead of the nerve (30 more triangles nationally): H0
  identical in every year, H1 median bottleneck 0.12 (max 0.48). Rook graph (352 point-contact edges dropped; the
  minimum-shared-boundary rule at threshold zero): H0 median 0.14 (max 0.36), H1 0.24 (max 0.60). The choice of complex moves
  the diagram less than count noise does. Positive length thresholds from the Census adjacency file's Length field were not
  run. Phase 5's "land-only" variant was not run either: the nerve is already built on land polygons.
- GUDHI returns a denormal (about 1e-308), not 0, for the bottleneck distance of identical diagrams; `distances.distance` clamps
  values below 1e-12 to 0.
- **P6-h Distances tab:** heat map of every pair of years, each year against the year before with the noise floor drawn, and
  the robustness table. **P6-i Merge Tree tab:** the top-N classes on display as a dendrogram hanging from the peaks; a class
  whose parent is hidden is linked to its nearest displayed ancestor; not linked to a map. **P6-j Methods tab:** renders
  `docs/METHODS.md`; formulas are protected from the markdown renderer and typeset by MathJax from a CDN (raw TeX offline).
- **P6-k Geography labels are generic** (`state.geo_label`: USPS code from the FIPS). The app needs no change for a new state.
- **P7-a Guides** in `Guides/`: continuance manual (how to add a state; updated after every message that changes the project),
  economist's guide, memo to Adams, topology study map, proposal. External links marked as checked or unchecked in each file.
- **P7-b `docs/METHODS.md` completed:** section 1 (the nerve), section 6 (fixed pairs, event study, both bootstraps), 6a
  (vineyards), 6b (distances and the noise floor). `README.md` rewritten.

## 2026-11-15 — Basins tab by state (Claude, at Seth's request; flag any you disagree with)
- **P6-l The Basins tab asks for a state first.** Its own State picker (prompt, National, then every state with basins) drives
  the tab; the sidebar Geography still moves the picker (one way), the picker never changes the sidebar. Two sources:
  **own** = the state's own geography `state:XX` (state + buffer, own complex and EB prior; built for CA only) and
  **national** = the stored national basins cut at the state line (`national_conus@XX`, `state.clip_geo`), available for all
  48 lower states and DC with **no recomputation**. A state with its own geography opens on it. In the clipped view the
  whole-basin columns are the national ones and the table adds the in-state part (counties, 13+ pop, whether the peak is in
  the state); a basin whose peak is in another state is listed but has no marker. Colours are the national map colouring.
  Why: Seth asked for every state; the national watershed already assigns every lower-48 county, so the state views of it
  cost nothing and are exact. They are not the same object as a `state:XX` basin (different prior, no buffer), so the tab
  labels which one is on screen. **Alaska and Hawaii are not listed:** they are in the panel but not in `national_conus`
  (contiguous only), and no `state:02` / `state:15` is built. CT is one supervertex; DC is one county.

## 2026-11-15 — Alaska and Hawaii out; every contiguous state and DC get a state + buffer geography (Seth)
- **S-a Alaska (02) and Hawaii (15) are left out of the project.** Reasons (Seth): (1) neither is an EHE jurisdiction:
  no county of either is a Phase I county and neither is a Phase I rural state (checked 2026-11-15 against
  `Data/reference/ehe_phase1.csv`; `ehe_any` is false for every AK and HI row of the panel), so they carry no treated
  units; (2) they do not share the topology of the contiguous US: neither has a land neighbour in another state, so the
  out-of-state buffer of D11 is empty, and Hawaii's counties are separate islands, so their nerve has no edges until the
  `islands` policy invents some. Any H0 / H1 structure there would come from that policy, not from the data. Their rows stay
  in the panel (raw data untouched); they are simply in no geography. This makes the CONUS exclusion in `national_conus`
  a decision and not only a geometry fact (corrects the "data availability" reading of 2026-11-15).
- **S-b Every contiguous state gets `state:XX` with `buffer: true`, as California has (D11).** Built 2026-11-15 for the
  47 other lower-48 states, Connecticut included at Seth's instruction: `state:09` is the CT supervertex (G0-3) plus its
  buffer, so its own map holds one in-state vertex.
- **S-c DC is a quasi-state, one-county observation:** `state:11` = the District (state and county at once) plus its
  Maryland and Virginia buffer. Its diagrams keep only classes whose peak is DC itself, so the DC view is a statement about
  one county against its neighbours, not a within-state topology.

## 2026-11-15 — State border on every state map; Connecticut data checked (Claude, at Seth's request)
- **P6-m Bold state border on every state view** (`state:XX` and the clipped `national_conus@XX`): the union of the state's
  own counties, drawn as a white halo under a 3.2 px near-black line. It is drawn as two `layout.map.layers` (below = ""),
  not as a trace: plotly re-inserts a restyled choropleth above earlier line traces, so a trace-drawn border ends up under
  the fill after the first year change (seen in Chrome). A one-entry trace keeps "state border" in the legend.
  The same re-insertion already puts the fill over the EHE outlines and the red selection outline (pre-existing; not changed).
- **Connecticut data (answer to Seth, not a decision):** AtlasPlus flags all 8 historical CT counties "Data not available"
  for HIV diagnoses and prevalence in every year 2008–2024 (136 / 136 rows each); the 9 planning regions carry numbers in
  every year (diagnoses: 117 published, 36 suppressed of 153). Pre-redistricting county data is therefore not in our source;
  planning-region data exists for the whole period, not only 2022–2024. Replacing the CT supervertex by the 9 regions (all
  years, all geographies) would need planning-region polygons (not in `Data/reference`; the 2020 TIGER / cartographic files
  have the old counties) and 13+ denominators for the regions; the 2025 adjacency file already has their adjacencies. G0-3
  stands until Seth decides.

## 2026-11-15 — CT-a: Connecticut's planning regions replace the supervertex (Seth; replaces G0-3)
- **Decision (Seth):** the nine CT planning regions (09110–09190) are ordinary county-equivalents in the panel, every complex
  (national, `state:09`, and the buffers of MA, NY, RI) and the event study. `panel.include_ct: true`. No supervertex remains.
- **Why it is possible:** AtlasPlus re-reported CT HIV diagnoses and prevalence on the planning regions for every year
  2008–2024; the eight legacy counties are "Data not available" in every year, so the old-county design was never an option.
- **Geometry:** TIGER/Line 2024 polygons for the nine regions only (downloaded 2026-11-15, `SOURCES.md`); every other county
  stays TIGER/Line 2020. The two vintages draw the CT state line up to about 3 cm apart, so `complexes.build_nerve` gained two
  seam rules: overlaps up to 1e-9 deg² (about 9 m²; largest seen 1.07 m²) count as line contacts, and a triple containing a
  region closes if its three pairwise contacts come within 2e-6 deg (about 20 cm; symmetric minimum over the three ways of
  forming the triple intersection). Without them: a fatal overlap error, then β1 = 4 spurious holes. With them every geography
  has β = (1, 0), and the 35 contacts involving a region equal the Census 2025 adjacency file exactly (tested). Clipping the
  regions to the 2020 outline was tried and rejected (unstable overlay; produced a 78 m² overlap). Elsewhere in the US the 2020
  polygons have no overlap, so the rules change nothing there: the 44 state geographies away from CT are byte-identical.
- **Denominators (13+):** 2020–2024 = CDC's implied population (prevalence cases ÷ rate; published for all nine regions);
  2008–2019 = CT's Census total × CT 13+ share × the region's median 2020–24 share (`denominators.ct_region_pop`, unchanged
  method, tag `ct_census_x_region_share`). **Approximation:** region shares are held at their 2020–24 level before 2020.
  `pop_total_census` is missing for the regions (no Census series on regions before Vintage 2022).
- **Effect on the event study (national, annual):** 453 fixed pairs (was 451; 447 unchanged, 4 lost, 6 new, all in the
  Northeast; 3 now involve a CT region); 48 state clusters (was 47); treated pairs 29 (unchanged). Post-period joint test
  F = 0.91, p = 0.46 (was 0.90, 0.47); wild bootstrap p = 0.59. Pre-trend test F = 3.45, p = 0.0014 (was 4.40, 0.0002);
  wild bootstrap p = 0.17. The finding (no detectable EHE effect on prominence) is unchanged. Python matches fixest to 1e-13.
- **Not redone:** BYM2 for national (Stan not installed here; the stored runs use the old vertex set and are hidden in the app
  by a stale-surface check); the Phase 4 spike report (a dated milestone document; it describes the supervertex design).

## 2026-11-19 — G-1: GitHub, and which data are published (Seth)

- **Remote:** `origin` = https://github.com/seth-meyer/TDA-EHE (first pushed 2026-11-19, merged with GitHub's initial commit).
- **Ground rule 7 changed.** *Reason (Seth):* every input is publicly retrievable; nothing is confidential. The rule existed
  for size and churn, not privacy, so it is kept where those apply:
  - `Data/raw/` is committed (2.2 MB: `atlas_all.parquet` and the pre-Alabama backup). It changes rarely.
  - `Data/derived/` (184 MB, about 2,300 files, rebuilt by the pipeline) is NOT committed, because each rebuild would add up to
    that much to the permanent history. It is published as a release asset, `tda-ehe-derived-v1.zip` on release `data-v1`.
    A rebuild that changes it gets a new release (`data-v2`, ...) and the README's links are updated.
  - The Census shapefiles and adjacency file (169 MB; two files of about 80 MB) go on the same release as
    `tda-ehe-reference-v1.zip`: too close to GitHub's per-file limits to commit, and the build needs them.
  - `Data/interim/` stays local (rebuilt in a minute from `Data/raw`).
- `docs/BUILD_PROMPT.md` is left as written (it is the original specification); this entry supersedes its rule 7.

## 2026-11-20 — P6-n: map zoom and pan limits (Seth; the STI Forecasting app's rule, D-39 there)

- **P6-n Every map (Map ↔ Diagram, Basins, Data & Noise) zooms out no further than 1:1, in no further than 3× past it, and
  pans only near its geography.** 1:1 is the view in which the geography's box just fits the map window, less 0.12 zoom
  levels (about an 8% margin); the maximum is 1:1 + log₂3 zoom levels; panning is held to the 1:1 view widened by a quarter
  of the window on each side, so the geography can slide a little toward any edge but cannot be lost. Same constants and
  formula as STI Forecasting.
- **The box is the whole drawn geography:** for `state:XX`, the state plus its buffer ring (D11); for `national_conus`, the
  lower 48; for a clipped `national_conus@XX`, the state. *Why:* that is the view the maps already opened on, and the buffer
  counties are part of the complex (they carry f, peaks and basins), so none of them may become unreachable at the outer limit.
  The state itself stays marked by its bold border (P6-m).
- **How:** `plots.base_map` puts the box in `layout.meta.tda_map.fit`. The maps are shinywidgets FigureWidgets, so there is
  no output binding to extend as in STI; `app/map_limits.py` is one page script that finds each Plotly graph div as it appears
  and, after every draw, sets MapLibre's minimum zoom, maximum zoom and pan bounds from the map window's real size. A new map
  (another geography) opens at 1:1. Until the user moves it, a change in the map's size re-fits it; after that only the limits
  are recomputed (the wheel counts as a move: MapLibre's wheel zoom carries no DOM event, so it is caught separately). When the
  script re-frames it also updates plotly's record of the view, so a year change keeps the frame, and plotly's double-click
  goes back to 1:1. `plots.view_box` now uses the same 0.12 margin (`plots.FIT_PAD`, was 0.05), so the server's first frame and
  the browser's 1:1 agree.
- **Checked in headless Chrome** (national, CA, RI; Map ↔ Diagram, Data & Noise, Basins): each map opens at 1:1 with the
  whole box visible and cannot zoom out past it; zoom in stops at exactly log₂3 above it; a far drag stops at the pan bound;
  a year change keeps a moved view and keeps an unmoved one at 1:1; after a resize the limits follow the new size and a
  zoomed view is kept; double-click returns to 1:1.
- **Not changed (pre-existing):** a map does not resize with the browser window until its next redraw (a year or layer change);
  the limits follow it then.

## 2026-11-28 — L-1: licences (Seth)

- **Code is MIT** (`LICENSE`; `pyproject.toml` `license = "MIT"`, `license-files`). *Reason:* the aim is reuse and replication
  by anyone, public agencies and consultancies included; MIT is the most widely recognised permissive licence and matches
  GUDHI's own.
- **Derived data and documentation are CC BY 4.0** (the `data-v1` release tables, `docs/`, `Guides/`, `reports/`). *Reason:*
  MIT is a software licence and fits data and prose badly; CC BY asks only for credit.
- **Raw inputs are not relicensed:** they come from federal sources (CDC AtlasPlus, Census, HHS) and are credited in
  `Data/reference/SOURCES.md`.
- **Ownership:** UW System Administrative Policy 1305 (formerly 190) vests software created as individual scholarship in its
  creator. This assumes none of the code was written in a paid development role or under a grant with its own IP terms.
- **GUDHI:** some GUDHI modules depend on GPL code (CGAL, Miniball, PyKeOps). Publishing this repository's source under MIT
  is unaffected; a packaged bundle that ships GUDHI must follow those terms (see the `pyproject.toml` comment).
- **Not done:** the `data-v1` release notes do not yet state the data licence.

## 2026-11-29 — G-2: GitHub repository renamed Shiny-TDA (Seth)

- **Remote:** `origin` = https://github.com/seth-meyer/Shiny-TDA.git (was `TDA-EHE`; GitHub redirects the old URL, but every
  reference now uses the new one: README clone and release links, CLAUDE.md). Supersedes the remote line in G-1.
- **Unchanged:** the local folder (`~/Workshop/Shiny Projects/TDA-EHE`), the Python package (`tda_panel`), and the release
  asset names (`tda-ehe-*-v1.zip` on `data-v1`).

## 2026-11-29 — G-3: public deployment; data release in Cloudflare R2 read through one data layer (Seth)

- **Primary repository:** `~/Workshop/Shiny Projects/Shiny TDA` (a clone of `seth-meyer/Shiny-TDA`, with the git-ignored
  `Data/` copied in). Every push comes from here; `~/Workshop/Shiny Projects/TDA-EHE` is a frozen copy. Supersedes the
  folder named in G-2.
- **Data publication:** the app's inputs are published as an immutable release, `tda-ehe/v1.0.0` in the Cloudflare R2
  bucket `research-data` (2,115 files, 208.6 MB; `data_release.json`, `scripts/data_release.py`), with a manifest giving
  each file's SHA-256, MD5, rows, row groups, compression and schema, plus sources and licence (CC BY 4.0, L-1). This
  replaces the `data-vN` GitHub release asset of rule 7 (no such release exists on GitHub). `Data/derived` is still
  never committed. A changed table is a new release name, never an overwrite.
- **Data layer:** `app/data_access.py`, used by `Store` for every read. `DATA_MODE` unset = the old code path
  (`pandas.read_parquet` on `Data/`); `DATA_MODE=remote` reads the pinned release (`state.DATA_RELEASE`) through DuckDB
  `httpfs`, one connection per Shiny session. No analysis, table, threshold or sign changed.
- **Exactness, checked:** every file read remotely equals the local read (`assert_frame_equal`, `check_exact=True`).
  Two DuckDB behaviours had to be undone to get there: all-null columns and int16 years are cast back to the stored
  Arrow schema, and the `priors_*` files (columns `A_ml` and `a_ml`, which DuckDB treats as the same name) are read by
  position. Suite: 432 pass locally; the 37 app tests pass in remote mode.
- **Hosting:** Posit Connect Cloud from GitHub (`app.py` loads `app/tda-app.py`; Python 3.12; `requirements.txt` from the
  new `app` dependency group). Settings and open items: `docs/DEPLOYMENT.md`. Not yet deployed; no custom data domain yet
  (r2.dev is for development only).

## 2026-11-29 — G-4: the project is Shiny-TDA; one entry file at the root (Seth)

- **Names:** project, README, CLAUDE.md and app title Shiny-TDA (was TDA-EHE); `pyproject.toml` name `shiny-tda` (was
  `tda-panel`). Kept on purpose: the Python package `tda_panel` and its `tda-panel` CLI (Seth: rename names and files,
  not packages), "TDA" where it names the method, and dated records (DECISIONS, PROGRESS history, BUILD_PROMPT, the memos).
- **Entry point:** `app/tda-app.py` → `shiny-tda-app.py` at the root, which puts `app/` and `src/` on the path itself; the
  separate `app.py` loader is gone. It is Connect Cloud's primary file (a hyphenated module imports fine: checked with
  `importlib` and uvicorn's `shiny-tda-app:app`).
- **Folder:** `~/Workshop/Shiny Projects/Shiny TDA` → `.../Shiny-TDA`. The frozen `TDA-EHE` folder keeps its name.
- **Data release:** republished as `shiny-tda/v1.0.0` (same bytes as `tda-ehe/v1.0.0`, which was deleted: no deployed app
  read it). The app pins `shiny-tda`. The GitHub repository was already Shiny-TDA.

## 2026-11-29 — G-5: deployed to Posit Connect Cloud from the command line (Seth)

- **Live:** https://01a2296d-9a8e-4945-0db3-c7cd10cc256e.share.connect.posit.cloud/ (account `seth-meyer`, Free plan,
  public), deployed with rsconnect-python 1.34.1 (`scripts/deploy_connect_cloud.sh`; Seth: "push it to posit by CLI").
  Not linked to GitHub: pushing to `main` does not redeploy; running the script does, to the same content.
- **Bundle:** code only (about 1 MB): `Data/`, `reports/`, `tests/`, `Guides/` and build outputs excluded; variables
  `DATA_MODE=remote`, `DATA_BASE_URL` (r2.dev for now). Python 3.12 from the new `.python-version` (rsconnect's
  `--override-python-version` is deprecated).
- **Checked hosted:** footer `data release shiny-tda v1.0.0`, map and diagram render, two sessions at once, republish keeps
  the URL, framing allowed. Before deploying, the committed code alone (no `Data/` at all) ran in remote mode.
- **Fixed on the way:** the navbar title still said TDA-EHE (`shiny-tda-app.py`); now Shiny-TDA.
