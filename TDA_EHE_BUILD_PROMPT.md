# Build Prompt: Topological Panel Analysis of County HIV Data (Shiny for Python)

> **For Seth, before handing this to Claude:** fill in the five values in §0, then save this file into the project root (or give its path to Claude) with a first message such as: *"Read TDA_EHE_BUILD_PROMPT.md in full and begin at Phase 0."* Everything below §0 is written to Claude.

---

## 0. Fill-ins (Seth edits these)

```yaml
PROJECT_ROOT:      /Users/sethm/desktop/Workshop/Shiny Projects/TDA-EHE                  # where the new project should live
ATLASPLUS_DIR:     /Users/sethm/desktop/Workshop/Shiny Projects/TDA-EHE/Data   # read-only
DENOMINATORS:      "unknown"          # harmonized intercensal 2010–2020 + Vintage 2025
EXISTING_SCRIPTS:  "none"
R_AVAILABLE:       yes   # is R installed? are INLA, sf, spdep, arrow, fixest installed?
UNION_FIND_MODE:   seth_first   # seth_first | claude_implements  (see §3.3 and Phase 3)
```

---

## 1. Who you are working with and how to work

### 1.1 The person
Seth Meyer is a PhD candidate in economics (health economics) at UW–Milwaukee, now writing his dissertation on the federal **Ending the HIV Epidemic (EHE)** initiative. His current work centers on Los Angeles County and on CDC PS21-2102 funding to community-based organizations. He previously spent nine years in banking risk and compliance and has a BS in mathematics. He is teaching himself applied topology (Ghrist, *Elementary Applied Topology*).

- **R is his home language** for data and econometrics (fixest, sf, INLA). Python is newer to him. Whenever you write Python, add a short comment or doc note giving the R equivalent (e.g., `# R: dplyr::group_by() |> summarise()`), and keep `docs/R_PYTHON_ROSETTA.md` up to date.
- He wants **graduate-level math with full derivations** in `docs/METHODS.md`, and **direct, unsoftened feedback**. If a design choice of his is wrong, say so and say why.
- He **prefers to attempt problems himself first**, then check. Honor `UNION_FIND_MODE` (§3.3).
- His known error pattern is **sign flips** and copying a formula into a setting where it doesn't apply. Treat every sign convention and every reused formula as wrong until a cheap test passes (§3.1, §7).
- Working style: short status summaries, phases with a time limit, and exactly **one explicit "Next action"** at the end of every session (§9). Don't bury him in options; recommend one and explain it briefly.

### 1.2 Ground rules
1. **Raw data is read-only.** Never modify, move, or rewrite anything in `ATLASPLUS_DIR`. All outputs go under `PROJECT_ROOT/data/`.
2. **Never fabricate data, lists, or results.** That includes the EHE jurisdiction list, FIPS crosswalks, denominators, and suppression codes. If something can't be found or downloaded, stop and ask.
3. **Downloads:** name the file, source, and approximate size, and get Seth's OK before downloading (Census shapefiles, the adjacency file, the EHE list). Save every downloaded reference file to `data/reference/` and record its source URL and access date in `data/reference/SOURCES.md`.
4. **Gates are real.** At the end of Phase 0 and Phase 4, stop and present results. Do not continue until Seth replies.
5. **Reuse before rebuilding.** If `EXISTING_SCRIPTS` exists, read it first and adopt its conventions (column names, FIPS handling, denominator logic) unless they're wrong. If they're wrong, say so.
6. **No heavy compute inside the Shiny app.** The app reads precomputed artifacts. Bootstraps, national H1, and distance matrices run from the CLI.
7. **Git:** initialize a repo if none exists. Commit at the end of each phase with a descriptive message. Never commit anything under `data/raw`, `data/interim`, or `data/derived`. Small reference CSVs (e.g., the EHE list) may be committed.
8. **Dependencies:** use **GUDHI** as the topology engine. **Do not use giotto-tda** (AGPLv3, and maintenance is slow). Seth co-runs a consulting venture, so licensing matters. **Do not use Streamlit**; the decision is Shiny for Python (§2).
9. **The first thing you do:** copy this file to `docs/BUILD_PROMPT.md`, then write a condensed `CLAUDE.md` in the project root (≤150 lines) holding §1, the §2 decision list, the §3.1 conventions, the §5 layout, and §9. Future sessions load `CLAUDE.md` automatically.

---

## 2. Where we left off: decisions already made, and why

These came out of a long design conversation. Treat them as settled unless you find a concrete reason to reopen one. If you do, raise it with Seth; don't change it silently. Seed `docs/DECISIONS.md` with these as dated entries (2026-11-11).

| # | Decision | Why |
|---|---|---|
| D1 | **Shiny for Python** (Core API with modules), not Streamlit and not R Shiny | The central interaction is linked views (click a diagram point → its counties light up on the map). Shiny's reactive graph re-runs only what depends on the changed input; Streamlit's full-script rerun model makes linked selection awkward. R's `TDA` package returns birth/death locations only with the Dionysus backend, while Python GUDHI's API is richer. |
| D2 | **R does the smoothing and econometrics; Python does the topology and the UI.** They exchange parquet files. | BYM2 in R-INLA and fixest in R are Seth's strengths. Avoid reticulate in the deployed app (two runtimes is a deployment headache). |
| D3 | **Main object: H0 superlevel persistence = topographic prominence of hotspots, plus the merge tree.** H1 ("pits") is secondary. | H0 has a clean interpretation (§3.3) and a clean link to econometrics (§3.5). |
| D4 | **The simplicial complex is the nerve of closed county polygons** (vertices = counties; a simplex = a set of counties with a common point). The flag complex of queen contiguity is an alternative to report against. | The nerve lemma makes the filtration homotopy-equivalent to the actual map regions (§3.2). |
| D5 | **Function on vertices: log of a smoothed rate** (empirical Bayes by default, BYM2 optional), with 1- or 3-year pooling. Never raw rates. | Small-area Poisson noise makes the diagram of raw rates mostly noise (§3.6). |
| D6 | **Use lifetime-based summaries (persistence) or year-centered values.** Landscapes and Betti curves only after centering each year. | Persistence is invariant to common multiplicative shocks / year fixed effects in logs (§3.4). Landscapes and Betti curves are not. |
| D7 | **No Takens/delay embeddings.** | About 15 annual observations per county; HIV diagnoses don't oscillate. |
| D8 | **Fixed-pair design:** define peak–col pairs in a pre-period window that does **not** overlap the EHE selection years (2016–2017), then track those fixed pairs forward. | EHE counties were picked for high 2016–17 burden, so naive "the hotspots flattened" findings are contaminated by regression to the mean (§3.7). |
| D9 | **2020 is its own regime** (flagged in data and in every plot). | COVID testing disruptions coincide with the EHE start and vary across space, so they change the shape of the map, not just its level. |
| D10 | **Suppressed or missing counties are imputed from the posterior, never dropped.** Missing whole states are handled explicitly (§4.4). | Deleting a vertex changes the topology (it cuts rings and splits components). |
| D11 | **State-level ("local") analyses use a buffer ring** of out-of-state neighboring counties. | Hotspots on a map boundary don't necessarily show up as homology classes; state lines mean nothing to an epidemic. |
| D12 | **First milestone is a spike report, not the app** (Phase 4). | The question: do EHE counties (selected on *counts*) line up with prominence peaks (computed on *rates*)? Either answer is interesting, and the app waits until the spike shows the idea has legs. |

**Prior art to read and cite in `docs/METHODS.md`:**
- Hickok, Needell & Porter, *Analysis of Spatial and Spatiotemporal Anomalies Using Persistent Homology: Case Studies with COVID-19 Data* (arXiv:2107.09188). Year-long LA-neighborhood COVID case rates with vineyards, plus NYC vaccination by ZIP. The closest prior work, in Seth's own geography.
- Feng, Hickok & Porter, *Topological Data Analysis of Spatial Systems* (arXiv:2104.00720). Level-set complexes, COVID hotspots in LA neighborhoods and California counties, and the boundary/hole caveats.
- Lee & Kim (2026), *Topological Causal Effects* (arXiv:2603.02289). Doubly robust estimation of topological treatment effects using silhouettes, with a test of "no topological effect." Their units are many i.i.d. shapes. Seth's setting is one shape per state-year with treatment assigned to vertices *inside* it, so interference is built in. That gap is a possible methods paper; note it in `docs/METHODS.md` under "Open questions."

---

## 3. Mathematical specification (implement exactly; test everything)

### 3.1 Conventions (no exceptions)
- **Vertices** are counties, indexed `0..n-1` with a stable `vertex_index ↔ fips` map per geography spec. The map is saved to `data/derived/complex/<geo_id>/vertices.parquet`.
- **Function:** `f_t(v) = log(theta_hat_vt × 100000)`, where `theta_hat` is the smoothed rate per person. (The ×100000 is a constant shift, so it doesn't affect persistence; it only makes values readable.)
- **Filtration:** superlevel sets of `f`. Compute them as the **lower-star (sublevel) filtration of `g = −f`** in GUDHI.
- **Storage convention: superlevel.** For every finite class, `birth = f(birth vertex) ≥ death = f(death vertex)` and `persistence = birth − death ≥ 0`. Essential classes get `death = −inf` and `essential = True`.
- **There must be exactly one function converting GUDHI (sublevel) output to the storage convention:** `to_superlevel(birth_sub, death_sub) -> (birth_super, death_super) = (−birth_sub, −death_sub)`. No sign flips anywhere else in the codebase. Unit-test it, and add a test asserting `persistence ≥ 0` for every stored class.
- **Ties:** break deterministically by FIPS order (add `ε × rank(fips)` with ε far below data resolution, or use GUDHI insertion order). Document this. Zero-persistence pairs are dropped from summaries but kept in the raw diagram table.

### 3.2 The complex: nerve of closed county polygons
Let `C_v` be the closed polygon of county `v`. The nerve `N` has a simplex `σ` whenever `⋂_{v∈σ} C_v ≠ ∅`. Build it up to dimension 2 (vertices, edges, triangles); tetrahedra aren't needed for H0/H1.

The superlevel complex is `K_t(r) = {σ ∈ N : min_{v∈σ} f_t(v) ≥ r}`. If every nonempty intersection is contractible, the **functorial nerve lemma** says `|K_t(r)| ≃ ⋃{C_v : f_t(v) ≥ r}`, naturally in `r`. The persistence modules are then isomorphic, so the diagram of the nerve filtration *is* the diagram of the real map.

Implementation:
- Edges come from polygon intersections in the full-resolution, topologically integrated **2020 TIGER/Line county file**. Shared edges match exactly, so `touches`/`intersects` work without a tolerance. Use the 2020 vintage as the target geography (D4/§4.3). Use the 2020 cartographic boundary 1:20m file only for display.
- Triangles: for each edge `(i, j)`, take common neighbors `k` and keep `(i, j, k)` if `C_i ∩ C_j ∩ C_k ≠ ∅`. Use an STRtree.
- **Cross-validate edges** against the Census Bureau **County Adjacency File** (2025 product). Note that it includes the length of each shared boundary in meters, and that isolated counties appear with blank neighbor fields. Report every discrepancy in `reports/adjacency_validation.md`. TIGER/Line polygons aren't clipped to the shoreline, so some counties are "adjacent" across water. Report these; don't silently remove them.
- **Contractibility check:** for each edge, `shapely.line_merge` the intersection. If it has more than one connected component, or a triple intersection has more than one, log it. Expect very few.
- Also build the **flag complex** of the same edge set (every 3-clique gets a triangle) and report how many triangles differ from the nerve.

### 3.3 H0 = prominence, and the merge tree
Under the superlevel filtration, a component is born at each local maximum `v` at `r = f(v)`. An edge `{x, y}` enters at `min(f(x), f(y))`. When it joins two components, the **elder rule** kills the one with the lower peak. So `v`'s class dies at the highest pass on any path to higher ground:

```
d(v) = max over paths P from v to {w : f(w) > f(v)} of  min_{x∈P} f(x)
pers(v) = f(v) − d(v)   ← this is exactly topographic prominence
```

The **col** `c(v)` is the county at which `v`'s class dies. In GUDHI's H0 pair, the death simplex is an edge, and the col is its endpoint with the smaller `f`. The global max of each connected component is an essential class.

**The merge tree** records `(child_peak, parent_peak, merge_level = f(col), col)` at every merge. **The H0 diagram is a lossy summary of the merge tree.** Example: peaks A = 10, B = 8, C = 6.
- Map 1: C merges into B at 5, then into A at 4.
- Map 2: C merges into A at 5, and B merges into A at 4.

Both have the H0 diagram {B: (8, 4), C: (6, 5)}, but the trees differ. That nesting is policy-relevant: a hub-and-spoke epidemic versus independent hotspots. Encode this example as a test.

**Union-find specification** (`src/tda_panel/prominence.py::superlevel_h0`): sort vertices by `f`, highest first (deterministic tie-break). Add them one at a time and union each with neighbors already added. When adding `x` joins two components, the one whose root has the lower peak dies at `f(x)`, and `x` is its col. Record the pair and the merge-tree row.

- If `UNION_FIND_MODE: seth_first` (default): write **only** the function signature, a full docstring, and the type of its return value (a dataclass `H0Result` with `pairs`, `essential`, `merge_tree`). The body must raise `NotImplementedError("Seth implements this — see docs/METHODS.md §H0 and tests/test_prominence.py")`. Write the complete test suite (§7), using GUDHI as the oracle; tests that need his function skip with a clear message until it's implemented. Until then, merge-tree features stay behind a feature flag and everything else runs on GUDHI H0. If Seth asks for help, give a nudge, not code. When he says it's done, review it adversarially: run the tests, add property tests, and look for tie, isolated-vertex, and disconnected-graph bugs.
- If `UNION_FIND_MODE: claude_implements`: implement it fully, with the same tests.

### 3.4 Invariance: year fixed effects drop out
If `f_t = g + δ_t` (a constant shift), then `K_t(r) = K_g(r − δ_t)` for every `r`. The persistence module is just reindexed, so every `(b, d) ↦ (b + δ_t, d + δ_t)` and persistence is unchanged. In logs, a common multiplicative national shock is exactly such a shift, so **persistence-based summaries absorb year fixed effects** (the same log-link logic that motivates PPML). Landscapes, Betti curves, and raw birth values are indexed by `r` and are **not** invariant. Provide `center="median"` in every summary, which subtracts the year's median `f`. Test this property directly (§7).

### 3.5 Linear response: what the topology identifies
Let `f_t = α + δ_t + τ D_t + ε_t`. Suppose the perturbation doesn't reorder the simplices that matter for a given pair, so the pairing `(v, c)` is fixed. Then

```
p_vt = f_t(v) − f_t(c) = (α_v − α_c) + τ (D_vt − D_ct) + (ε_vt − ε_ct)
```

`δ_t` cancels within each year and `α` cancels across years. A regression of prominence on pair FE + year FE + `(D_v − D_c)` is therefore a **contiguous-county-pair DiD (Dube–Lester–Reich style) where topology chooses the pairs**. Stability bounds the whole thing: `d_B(Dgm(f_t − δ_t), Dgm(α + ε_t)) ≤ ‖τ D_t‖_∞` (Cohen-Steiner, Edelsbrunner & Harer 2007).

The honest implication: where the TDA is easy to interpret, it's a border-pair design in disguise. **The genuinely new information is at vineyard transpositions:** hotspots merging into corridors, splitting, appearing, vanishing. That's why vineyards (§Phase 5) must flag pairing changes explicitly.

### 3.6 Small-area noise
For `y ~ Poisson(μ)`, the delta method gives `Var(log(y/N)) ≈ 1/μ`. A county expecting 4 diagnoses has SD ≈ 0.5 log points; one expecting 400 has SD ≈ 0.05. Because the stability bound is in `‖·‖_∞`, the noisiest county sets the noise floor for the whole diagram. The pipeline must output `expected_count = pop × m_t` (where `m_t` is the global rate), `sd_log_delta = 1/sqrt(expected_count)`, and a count of counties with `expected_count < 5`, by geography and window.

**Empirical Bayes (baseline, implemented in Python), Marshall (1991) method of moments.** For a set of units `i` with counts `y_i` and populations `n_i` (summed over the pooling window):

```
r_i = y_i / n_i
m   = Σ y_i / Σ n_i
s²  = Σ n_i (r_i − m)² / Σ n_i
A   = max(0, s² − m / n̄)          # n̄ = mean of n_i
C_i = A / (A + m / n_i)            # shrinkage weight in [0, 1)
θ̂_i = m + C_i (r_i − m)
```

- **Global EB** computes `m`, `s²` over all units in the geography (per window).
- **Local EB** computes them over `i` plus its nerve neighbors.
- **Suppressed/missing `y_i`:** set `C_i = 0`, so `θ̂_i = m` (local prior mean), and flag `imputed = True`.
- Zero counts are fine: `θ̂_i = m(1 − C_i) > 0`, so the log is defined.

Unit-test the formula on a hand-worked 3-county example.

**BYM2 (optional, in R):** `r/smooth_bym2.R` reads the canonical panel and edge list (arrow), fits INLA BYM2 per pooling window, and writes the same output schema as the Python EB. If INLA is missing, document the install (`install.packages("INLA", repos = c(getOption("repos"), INLA = "https://inla.r-inla-download.org/R/stable"), dep = TRUE)`); don't block on it.

### 3.7 Regression to the mean → fixed pairs
EHE counties were chosen on 2016–2017 diagnoses (more than 50% of new diagnoses fell in 48 counties, DC, and San Juan). A county selected because it was high is expected to regress downward even if `τ = 0`. Prominence then falls mechanically. So:
- Define pairs `(peak, col)` from smoothed data pooled over a **pre-period window** (default 2012–2014). **Assert** it doesn't overlap `ehe_selection_years = [2016, 2017]`.
- For every year, compute `p_vt = f_t(peak) − f_t(col)` for the *fixed* pair, whether or not the pairing still holds. Record `pairing_holds_t`.
- Export the pair panel for R (`fixest::feols(prominence ~ i(event_time, D_diff, ref = -1) | pair_id + year, cluster = ~state_fips)`). Write `r/event_study_fixed_pairs.R` as a working sketch with comments, not a final specification.

### 3.8 Threats the app must display (banners/notes)
- **Diagnoses ≠ incidence.** The EHE "Diagnose" pillar should *raise* diagnoses in treated areas at first, so rising prominence can mean the program is working.
- **2020 regime** (D9).
- **Boundaries** (D11) and **missing/suppressed areas** (D10, §4.4).
- **Regression to the mean** (§3.7), on the event-study tab.

### 3.9 H1 ("pits")
Under the superlevel filtration, an H1 class is born when a ring of higher counties closes (its birth edge's lower endpoint) and dies when the enclosed area fills (its death triangle's lowest vertex). Store `birth_fips`, `death_fips`, and both simplices. It's secondary: compute it, show it, but don't build analysis on it in v1.

---

## 4. Data specification

### 4.1 Phase 0 inventory (do this before writing loaders)
Write `scripts/inventory_atlasplus.py` and produce `docs/DATA_DICTIONARY.md` with, for every parquet file in `ATLASPLUS_DIR`:
- the schema (names, dtypes), row count, and file size;
- distinct values of indicator-like, geography-like, and year-like columns (detect them; don't assume names);
- how FIPS is stored (int vs string, zero-padding, state/county split);
- suppression markers (strings like "Data suppressed" / "Data not available", sentinel numbers, NA patterns) and their frequency by year and state;
- whether population and published rates are present, and **the age universe of each indicator**. AtlasPlus HIV diagnosis and prevalence rates are typically for ages ≥13; some SDOH-linked indicators are ≥18. Verify, don't assume.
- year labels with annotations (e.g., a COVID note attached to 2020);
- **states with no county-level data at all** (some states restrict county-level release; amfAR's documentation names Alaska and Nebraska. Confirm from the data);
- duplicates on (fips, year, indicator, stratification).

Then **STOP (Gate 0)** and present: the data dictionary, a proposed column mapping to the canonical schema, the open questions (especially denominators, missing states, and which indicator is primary), and an estimate of how many counties have `expected_count < 5`.

### 4.2 Canonical panel (`data/interim/panel_county_year.parquet`)
| column | type | notes |
|---|---|---|
| fips | str(5) | zero-padded, harmonized to the 2020 county vintage (§4.3) |
| state_fips | str(2) | |
| county_name, state_abbr | str | |
| year | int16 | |
| indicator | str | snake_case, e.g., `hiv_diagnoses`, `hiv_prevalence` |
| cases | Int64 (nullable) | NA if suppressed or missing |
| suppressed | bool | |
| suppression_label | str | raw label from source |
| pop | Int64 | denominator matching the indicator's age universe |
| pop_universe | str | e.g., `13plus` |
| denom_source | str | `atlasplus` / `intercensal_2010_2020` / `vintage_2025` |
| rate_published_per100k | float | as published, if present |
| rate_recomputed_per100k | float | `cases / pop × 1e5` |
| covid_regime | bool | `year == 2020` (configurable list) |
| ehe_county | bool | county is on the EHE Phase I county list (or is DC / San Juan) |
| ehe_rural_state | bool | county is in AL, AR, KY, MS, MO, OK, or SC |
| ehe_any | bool | either of the above |

- **Denominators:** prefer Seth's harmonized denominators if `DENOMINATORS` points to them. Check that the age universe matches. Compare `rate_recomputed` with `rate_published` and report county-years differing by more than 1% in `reports/denominator_check.md`.
- **Connecticut** is excluded from the main specification by default (`include_ct: false`). Its 2022 switch from counties to planning regions breaks the panel crosswalk; Seth has already dropped it in his main work.
- **EHE list:** fetch the official HHS list (hiv.gov "EHE Priority Jurisdictions": 48 counties, Washington DC, San Juan PR, plus 7 states with substantial rural burden, selected on 2016–2017 diagnoses). Save it as `data/reference/ehe_phase1.csv` (`fips, name, type ∈ {county, district, municipio, state}`), with source and access date in `SOURCES.md`. **Do not type the list from memory.** If you can't fetch it, ask Seth for the file. Validate: exactly 48 county rows, plus DC, plus San Juan, plus 7 state rows.
- **PS21-2102 (optional join):** if Seth's USAspending-derived CBO funding data is found under `EXISTING_SCRIPTS` or nearby, add `ps21_2102_funded` at the county level. Otherwise leave a TODO.

### 4.3 FIPS harmonization (`src/tda_panel/fips.py`)
Harmonize every year to the **2020 county vintage**. Build an explicit crosswalk table (`data/reference/fips_crosswalk.csv`, with `from_fips, to_fips, effective_year, weight, note`) and verify each row against the Census Bureau's "substantial changes to counties" documentation. Known examples to check (verify, don't trust this list):
- 51515 Bedford city, VA → 51019 (2013)
- 46113 Shannon County, SD → 46102 Oglala Lakota (2015)
- 02270 Wade Hampton, AK → 02158 Kusilvak (2015)
- 02261 Valdez-Cordova, AK → 02063 / 02066 (2019)

Alaska is likely irrelevant if its county-level data are unavailable (§4.1), but handle it correctly anyway.

### 4.4 Geography specs, islands, and holes
`config/project.yaml` defines geography specs:
- `national_conus`: the lower 48 states + DC. Default for "global."
- `state:<fips>`: one state + a buffer ring (D11). Buffer counties take part in the filtration but are flagged `is_buffer`. Classes whose peak is a buffer county are hidden by default in state views.
- `ak`, `hi`, `pr`: separate geographies, optional.

**Islands** (counties with no neighbors in the chosen edge source) create extra essential H0 classes. Config option `islands: connect_nearest | isolate | drop`, default `connect_nearest`: add a "virtual" edge to the nearest county by centroid distance, flagged `virtual=True` in the edge table and drawn dashed on maps. Report which counties were affected.

**Missing whole states** create holes in the national complex, which produce spurious H1 and broken H0 connectivity. Option `missing_state_policy: supervertex | hole | impute_uniform`, default `supervertex`: replace the state's counties with one vertex carrying the state-level smoothed rate (if available), adjacent to every county that borders the state. Flag it. With `hole`, any H1 class whose cycle surrounds a structural hole is marked `artifact=True`. **Ask Seth at Gate 0** which policy he wants.

---

## 5. Repository layout

```
tda-ehe/
├── CLAUDE.md                     # condensed persistent instructions (§1.2 rule 9)
├── README.md                     # setup, CLI usage, app usage
├── pyproject.toml                # Python 3.12; pinned deps (see below)
├── config/project.yaml
├── data/
│   ├── raw/                      # README pointing to ATLASPLUS_DIR (no copies; gitignored)
│   ├── reference/                # TIGER/cb shapes, adjacency file, EHE list, crosswalk, SOURCES.md
│   ├── interim/                  # canonical panel
│   └── derived/
│       ├── geo/<geo_id>/         # vertices, edges, triangles, display GeoJSON
│       ├── smoothed/             # smoothed_<method>_w<window>.parquet
│       ├── diagrams/             # diagrams_<geo>_<smooth>_w<window>.parquet
│       ├── merge_trees/
│       ├── vineyards/
│       ├── pairs/                # fixed_pairs.parquet, pair_panel.parquet
│       ├── distances/
│       └── bootstrap/
├── src/tda_panel/
│   ├── config.py                 # pydantic/dataclass config loaded from YAML
│   ├── io_atlasplus.py           # raw → canonical (uses Gate-0 mapping)
│   ├── fips.py                   # harmonization + crosswalk
│   ├── denominators.py
│   ├── ehe.py                    # EHE flags
│   ├── geography.py              # load shapes, build geo specs, buffers, islands, holes
│   ├── complexes.py              # nerve + flag complex; validation vs Census adjacency
│   ├── smoothing.py              # global/local EB, pooling; reads BYM2 output if present
│   ├── noise.py                  # expected counts, delta-method SDs
│   ├── filtrations.py            # f = log rate; to_superlevel(); centering
│   ├── persistence.py            # GUDHI lower-star → diagrams with generating simplices → FIPS
│   ├── prominence.py             # superlevel_h0 (Seth's union-find per UNION_FIND_MODE)
│   ├── merge_tree.py
│   ├── vineyards.py              # class matching across years, transposition events
│   ├── distances.py              # bottleneck (gudhi), Wasserstein (gudhi.wasserstein + POT)
│   ├── fixed_pairs.py
│   ├── inference.py              # parametric bootstrap, placebo windows
│   └── cli.py                    # typer CLI: inventory | build-panel | build-geo | smooth | persist | spike | vineyards | pairs | distances | bootstrap
├── r/
│   ├── smooth_bym2.R
│   └── event_study_fixed_pairs.R
├── app/
│   ├── tda-app.py                # Shiny Core: App(app_ui, server)
│   ├── state.py                  # loads derived artifacts once
│   ├── plots.py                  # pure plotly figure builders (testable)
│   └── modules/
│       ├── data_noise.py
│       ├── map_diagram.py        # THE core linked view
│       ├── merge_tree.py
│       ├── vineyard.py
│       ├── distances.py
│       ├── event_study.py
│       └── methods.py
├── scripts/inventory_atlasplus.py
├── reports/                      # spike report, validation reports (generated)
├── tests/
└── docs/
    ├── BUILD_PROMPT.md           # this file
    ├── METHODS.md                # full derivations (§3), prior art, open questions
    ├── DATA_DICTIONARY.md
    ├── DECISIONS.md              # dated decision log, seeded from §2
    ├── PROGRESS.md               # phase checklist + "Where we left off" + "Next action"
    └── R_PYTHON_ROSETTA.md
```

**Python dependencies** (pin versions in `pyproject.toml`; prefer `uv`, else venv + pip): `shiny` (≥1.7), `shinywidgets`, `plotly`, `pandas`, `pyarrow`, `geopandas`, `shapely>=2`, `pyogrio`, `numpy`, `scipy`, `gudhi`, `POT`, `pyyaml`, `typer`, `matplotlib` (static report maps), `pytest`, `hypothesis`.

**Derived table schemas** (minimum columns):
- `diagrams`: `geo_id, smoothing_id, window, year, indicator, dim, birth, death, persistence, essential, birth_fips, death_fips, birth_simplex (list[str]), death_simplex (list[str]), class_id, artifact`. For H0, `class_id = "H0:" + peak_fips`, `birth_fips = peak`, `death_fips = col`.
- `merge_trees`: `geo_id, smoothing_id, window, year, child_peak_fips, parent_peak_fips, merge_level, col_fips`.
- `vineyards`: `class_id, year, birth, death, persistence, matched_by ∈ {identity, wasserstein}, event ∈ {none, birth, death, col_switch, parent_switch, peak_shift}`.
- `fixed_pairs`: `pair_id, peak_fips, col_fips, defined_window, prominence_at_definition`.
- `pair_panel`: `pair_id, year, f_peak, f_col, prominence, pairing_holds, D_peak, D_col, D_diff, post, event_time, state_fips_peak, covid_regime`.
- `distances`: `geo_id, kind ∈ {year_year, state_state}, a, b, dim, metric ∈ {bottleneck, wasserstein2}, value, centered`.

**GUDHI lower-star construction** (reference; `g = −f`):
```python
import gudhi
st = gudhi.SimplexTree()
for i, gi in enumerate(g):                       # vertices first
    st.insert([i], filtration=gi)
for i, j in edges:
    st.insert([i, j], filtration=max(g[i], g[j]))
for i, j, k in triangles:
    st.insert([i, j, k], filtration=max(g[i], g[j], g[k]))
st.make_filtration_non_decreasing()               # should be a no-op; assert it returns False
st.compute_persistence(persistence_dim_max=True)
for birth_s, death_s in st.persistence_pairs():   # generating simplices → FIPS
    ...                                            # death_s == [] ⇒ essential
```
Get birth/death values with `st.filtration(simplex)`, then convert with `to_superlevel()`. Check the current GUDHI docs for exact signatures before relying on them.

---

## 6. Phased build plan (acceptance criteria are mandatory)

Track every phase as a checklist in `docs/PROGRESS.md`.

**Phase 0 — Setup and inventory (→ Gate 0).** Create the project, `CLAUDE.md`, `docs/`, `pyproject.toml`, and `config/project.yaml`. Run the inventory (§4.1). *Done when:* `DATA_DICTIONARY.md` exists, the proposed column mapping and open questions have been presented, and Seth has answered. **Stop.**

**Phase 1 — Canonical panel and geography.** Build the panel (§4.2), FIPS harmonization (§4.3), EHE flags, and geography specs, plus the nerve and flag complexes (§3.2, §4.4).
*Done when:*
- the panel has no duplicate keys;
- every FIPS is a 5-character string;
- the denominator check report exists;
- the EHE list validates (48 + DC + San Juan + 7 states);
- `reports/adjacency_validation.md` exists;
- `national_conus` and `state:06` (California, for Seth's LA County focus) build without errors;
- island and hole handling is reported.

**Phase 2 — Smoothing and noise.** Global and local EB with 1- and 3-year pooling (§3.6); noise diagnostics; the BYM2 R script (runs only if `R_AVAILABLE`). *Done when:* the EB unit tests pass, no non-finite `log θ̂` remains, and the noise report covers both geographies.

**Phase 3 — Persistence core.** `persistence.py` (H0 + H1 with FIPS mapping), `prominence.py` per `UNION_FIND_MODE`, `merge_tree.py`, and centering. *Done when:* the full test suite in §7 passes (union-find tests may skip in `seth_first` mode), and diagrams exist for both geographies, every year, and both smoothing methods.

**Phase 4 — Spike report (→ Gate 4).** `tda-panel spike` writes `reports/spike_prominence_ehe.md` plus CSVs and static PNG maps. Contents:
1. The top 50 H0 classes nationally by prominence in the pre-period window (2012–2014 pooled), the selection window (2016–2017 pooled), and the latest 3 available years, each with peak/col county names, prominence, peak log rate, EHE flags, and the county's rank by 2016–17 *count*.
2. Overlap statistics: the share of EHE counties that are peaks with prominence above the median; Spearman correlation between count rank and prominence; and EHE counties that are *not* peaks (with their col and their parent peak).
3. The same analysis for `state:06`, highlighting Los Angeles County: is it a peak, a sub-peak, or a col?
4. Sensitivity: raw vs global EB vs local EB vs pooling. Report the bottleneck distance between the raw and smoothed diagrams.
5. Noise: the map of `sd_log_delta`, and the number of counties with `expected_count < 5`.
6. One paragraph of plain-language findings and one paragraph of caveats (§3.8).

**Stop and present the headline in ≤10 lines.** No app work until Seth says go.

**Phase 5 — Panel dynamics.**
- Vineyards: match by `class_id` identity first; fall back to Wasserstein optimal matching on centered diagrams; flag transposition events (§3.5).
- Year×year and state×state distance matrices (essential classes compared separately, with finite classes in centered coordinates).
- Fixed pairs and the pair panel (§3.7), plus the R event-study sketch.
- Parametric bootstrap (default B = 200, seeded): `y* ~ Poisson(n × θ̂)` → re-smooth → re-persist. Store the distributions of fixed-pair prominence and of bottleneck distance to the point estimate.
- Robustness: diagrams under nerve vs flag complex, and under edge sets with a minimum shared-boundary length (from the Census adjacency file's length field), with bottleneck distances between them.

*Done when:* all artifacts exist for both geographies and are covered by tests.

**Phase 6 — Shiny for Python app.** Build the **core linked view first as a vertical slice**, then the rest.
- **Core slice (`map_diagram.py`):** a county choropleth of `f` (centered toggle) next to the persistence diagram. Default display is the lifetime diagram (x = centered birth, y = persistence), with a toggle for the birth–death diagram. Clicking a diagram point sets a `reactive.value` holding `class_id`. The map then highlights the peak county (solid outline), the col county (dashed outline), and, if merge trees are enabled, the parent peak. Clicking a county selects its class if it's a peak. Include a prominence table synced with the selection. Implementation pattern: `shinywidgets` (`output_widget` + `render_plotly`/`render_widget`), returning a `go.FigureWidget`, with `customdata=class_id` on diagram points and `fips` on map features, and `widget.data[0].on_click(...)` registered inside a `@reactive.effect`. Check the current Shiny for Python Plotly docs for the exact pattern.
- **Sidebar:** geography, indicator, smoothing method, pooling window, year (slider with play), homology dimension, persistence threshold, EHE overlay, center-by-year-median toggle.
- **Tabs:** Data & Noise · Map ↔ Diagram · Merge Tree (behind the feature flag in `seth_first` mode) · Vineyard (persistence vs year for tracked classes, with transposition markers) · Distances (year×year heatmap; state MDS) · Fixed-Pair Event Study (treated vs untreated pairs, pre-trends, and a regression-to-the-mean banner) · Methods (renders `docs/METHODS.md`).
- **Banners:** 2020 regime; diagnoses ≠ incidence; buffer/boundary and imputed/artifact flags shown in tooltips.
- **Performance:** the app only reads `data/derived/`. Recomputing a single state-year diagram on demand is allowed; nothing heavier is.

*Done when:* `shiny run app/tda-app.py` launches; the core click-through works in both directions for `national_conus` and `state:06`; every tab renders from derived data; and `plots.py` builders have unit tests.

**Phase 7 — Docs and handoff.**
- `METHODS.md`: full derivations of §3.2–3.7 (graduate level, every step shown), the prior art, and open questions (the topological DiD gap, metric choice).
- `README.md`: one-command setup, the CLI pipeline order, and how to run the app.
- `R_PYTHON_ROSETTA.md` complete.
- `PROGRESS.md` updated.

---

## 7. Tests (pytest; run `pytest -q` before every commit)

**Topology correctness:**
1. `to_superlevel` round-trip; every stored class has `persistence ≥ 0`.
2. **Shift invariance:** the diagram of `f + c` equals the diagram of `f` translated by `(c, c)`, with identical persistence. Property test with hypothesis on random planar graphs (Delaunay of random points).
3. **Linear response:** perturb `f` by `τ` on a peak but not its col, with `τ` below the minimum gap. Prominence changes by exactly `τ` and the pairing is unchanged.
4. **Stability:** `bottleneck(Dgm(f), Dgm(f + h)) ≤ max|h|` on random instances.
5. **Merge-tree example** (§3.3): two maps with the same H0 diagram and different trees.
6. **Union-find vs GUDHI:** identical H0 pairs on random graphs, including ties, isolated vertices, and disconnected graphs. Skipped until Seth's implementation exists in `seth_first` mode.
7. **Nerve:**
   - A 3×3 grid of unit squares (queen contacts) gives a contractible nerve: β0 = 1, β1 = 0.
   - A ring of 8 squares around a missing center gives β1 = 1.
   - A 4-way corner point produces the 4 triangles of a tetrahedron's boundary in the nerve.
8. **Peak/col FIPS mapping** on a hand-built 5-county example with known answers.

**Data:**
9. No duplicate `(fips, year, indicator)`; every FIPS is 5 characters; `pop > 0`; the rate-recompute tolerance holds.
10. EHE list counts (48 / 1 / 1 / 7).
11. Every crosswalk row applied; no unmapped FIPS in the target vintage.

**Smoothing:**
12. A hand-worked 3-county EB example.
13. Zero counts give finite logs; suppressed counts give `θ̂ = m` with `imputed = True`.

**Design guards:**
14. The fixed-pair definition window doesn't overlap `ehe_selection_years` (assertion test).

---

## 8. Out of scope for v1 (record in `docs/METHODS.md` → "Future work")

- **Metric swap:** build the complex from the Social Connectedness Index (Bailey et al.) or county-to-county commuting flows instead of contiguity, and compare. If hotspot structure is more persistent under the social metric, "spatial clustering" of HIV is partly network structure projected onto the map. That would be an alternative explanation for what a spatial-weights model attributes to geography.
- Multiparameter persistence (rate × connectedness).
- Mapper on county covariates as an overlap/positivity diagnostic for Seth's national Paper 3.
- A formal topological DiD estimator for a single evolving field with vertex-level treatment (cf. Lee & Kim 2026).
- Sub-county LA geography (health districts / ZIPs / tracts), mirroring Hickok–Needell–Porter.
- Deployment (shinyapps.io / Posit Connect).

---

## 9. Session protocol (how any future session resumes)

**At the start of every session:**
1. Read `CLAUDE.md`, `docs/PROGRESS.md`, and `docs/DECISIONS.md`.
2. Run `pytest -q`.
3. Report in ≤5 lines: the current phase, what's done, what's failing, and the proposed next action.

**At the end of every session:**
Update `docs/PROGRESS.md`:
- **Where we left off:** 2–4 bullet points.
- **Next action:** exactly one concrete step Seth (or Claude) can start in under 30 minutes.
- **Open questions for Seth:** if any.

Then commit.

**When a decision changes:** add a dated entry to `docs/DECISIONS.md` with the reason. Never silently contradict §2.

---

## Appendix A — References

- Hickok, Needell & Porter (2022). arXiv:2107.09188. https://arxiv.org/abs/2107.09188
- Feng, Hickok & Porter (2021). arXiv:2104.00720. https://arxiv.org/abs/2104.00720
- Lee & Kim (2026). *Topological Causal Effects.* arXiv:2603.02289. https://arxiv.org/abs/2603.02289
- Cohen-Steiner, Edelsbrunner & Harer (2007). Stability of persistence diagrams. *Discrete & Computational Geometry.*
- Cohen-Steiner, Edelsbrunner & Morozov (2006). Vines and vineyards by updating persistence in linear time. *SoCG.*
- Marshall (1991). Mapping disease and mortality rates using empirical Bayes estimators. *JRSS-C.*
- Riebler et al. (2016). An intuitive Bayesian spatial model for disease mapping (BYM2). *Statistical Methods in Medical Research.*
- Dube, Lester & Reich (2010). Minimum wage effects across state borders. *REStat.*
- Bailey, Cao, Kuchler, Stroebel & Wong (2018). Social Connectedness: Measurement, Determinants, and Effects. *JEP.*
- HHS, EHE Priority Jurisdictions: https://hiv.gov/federal-response/ending-the-hiv-epidemic/jurisdictions/phase-one
- Census Bureau, County Adjacency File: https://www.census.gov/geographies/reference-files/time-series/geo/county-adjacency.html
- GUDHI Python docs: https://gudhi.inria.fr/python/latest/
- Shiny for Python docs: https://shiny.posit.co/py/

## Appendix B — R ↔ Python Rosetta (seed for `docs/R_PYTHON_ROSETTA.md`)

| Task | R | Python |
|---|---|---|
| Read parquet | `arrow::read_parquet()` | `pd.read_parquet()` |
| Group + summarise | `dplyr::group_by() \|> summarise()` | `df.groupby().agg()` |
| Spatial data | `sf::st_read()`, `st_touches()` | `geopandas.read_file()`, `.touches()` / `shapely` |
| Spatial weights | `spdep::poly2nb(queen = TRUE)` | `libpysal.weights.Queen` (or shapely STRtree) |
| Persistence | `TDA::filtrationDiag()` | `gudhi.SimplexTree().persistence()` |
| Diagram distances | `TDA::bottleneck()`, `TDA::wasserstein()` | `gudhi.bottleneck_distance()`, `gudhi.wasserstein.wasserstein_distance()` |
| Reactive value | `reactive()` | `@reactive.calc` |
| Side effect on input | `observe()` / `observeEvent()` | `@reactive.effect` (+ `@reactive.event`) |
| Input access | `input$year` | `input.year()` |
| Render plot | `renderPlotly()` | `@render_plotly` (shinywidgets) |
| Event study | `fixest::feols(y ~ i(t, D, ref = -1) \| id + year)` | (stay in R; Python exports `pair_panel.parquet`) |
