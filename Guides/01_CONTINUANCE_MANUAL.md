# Continuance Manual — the state geographies of Shiny-TDA

**Audience:** Claude (Opus 5.5 or later) working with Seth Meyer in a new session.
**Goal:** Seth can pick any state in the app's Geography menu and inspect it with every tab. Since 2026-11-15 every contiguous
state and DC is built (S-b, S-c); Alaska and Hawaii are out by decision (S-a). Use §4 to rebuild a state, or to add one only
if Seth reverses S-a. **Never rebuild or add geographies Seth has not asked for.**

> **Maintenance rule (binding).** This manual is a living document. Update it **after every message in which anything about
> the project changed**: add one line to §9 (Log), and rewrite §1 (Where to pick up) so it is true again. If you used this
> manual to add a state, also update the table in §7 and any step in §4 that turned out to be wrong or incomplete. A session
> that changes the project and leaves this file stale has not finished. `CLAUDE.md` §8 repeats this rule.

---

## 1. Where to pick up (rewrite this section every time)

*As of 2026-11-29.*

- **GitHub (G-2, 2026-11-29):** the repository is now `seth-meyer/Shiny-TDA`; `origin` = https://github.com/seth-meyer/Shiny-TDA.git.
  The primary folder is now `Shiny-TDA/` (G-3, G-4). README clone and release links and CLAUDE.md use the new name.

- **Built, end to end:** `national_conus` and `state:XX` for all 48 contiguous states plus DC (49 state geographies, each with
  its out-of-state buffer, D11): panel, geography, smoothing, diagrams, basins, fixed pairs, merge trees, vineyards,
  distances; every tab works for every one of them (checked in Chrome for CA, TX, ND, CT, DC). 432 tests pass (Mac, 2026-11-25).
- **Out by decision (S-a):** Alaska and Hawaii: not EHE jurisdictions, and no shared topology with the contiguous US.
- **Basins tab (P6-l):** asks for a state first; each state opens on its own state + buffer basins, with the national basins
  clipped to the state as the alternative source.
- **State border (P6-m):** every state map draws the state's outline in bold (layout layers, on top of the fill).
- **Map limits (P6-n, 2026-11-20):** every map zooms out no further than 1:1 (the state + buffer box fits the window), in at
  most 3x, and pans a quarter-window past the 1:1 frame. Nothing per state: the box comes from the geography's GeoJSON
  (`plots.geo_bounds`), so a new or rebuilt state gets the limits automatically. Committed and pushed with the rename (d477550).
- **Connecticut (CT-a, 2026-11-15):** the nine planning regions replaced the supervertex in the panel, every geography and the
  event study. Rebuilt: `_us`, national, CT, MA, NY, RI (the other 44 state geographies are byte-identical); R event study,
  wild bootstrap and parametric bootstrap re-run. National BYM2 is stale (built on the old vertex set) and hidden in the app.
- **Flagged, not fixed:** 15 of 4,800 EB prior fits are at the bound or unconverged, all in small states (§7). The app
  shows a warning on those surfaces (`Store.prior_flag`). Only one hits a basin snapshot: ND 2012–2014.
- **Reports not regenerated for all geographies:** `reports/{adjacency_validation,basin_snapshots,vineyards,distances}.md`
  still describe national + CA only (the `--geo` runs skip them). `reports/noise_report.md` covers everything on disk.
- **Basins memo (2026-11-15):** `Guides/06_MEMO_HOW_BASINS_ARE_BUILT.md` explains the watershed rule with two figures in
  `Guides/figures/` (illustrative graph) and the Los Angeles/Kern case from `state:06`. Documentation only; no code or data changed.
- **App entry point (G-4, 2026-11-29):** `shiny-tda-app.py` at the root (was `app/tda-app.py`, before that `app/app.py`); launch with
  `uv run shiny run shiny-tda-app.py`. It is also the deployment entry point (no separate `app.py`).
- **Project folder (G-3, G-4, 2026-11-29):** `~/Workshop/Shiny Projects/Shiny-TDA` is the primary repository (a clone of
  `seth-meyer/Shiny-TDA` with `Data/` copied in); all pushes come from here. It has no `.venv` yet: run `uv sync`.
  `~/Workshop/Shiny Projects/TDA-EHE` is a frozen copy.
- **Public deployment (G-3):** data release `shiny-tda/v1.0.0` in R2 bucket `research-data` (every file verified identical
  to the local reads); `app/data_access.py` switches local/remote with `DATA_MODE`; Posit Connect Cloud settings in
  `docs/DEPLOYMENT.md`. Not deployed yet; no custom data domain yet.
- **Licences (L-1, 2026-11-28):** code MIT (`LICENSE`, `pyproject.toml`); derived data and docs CC BY 4.0 (README,
  "Status and licence"). The `data-v1` release notes do not state the data licence yet.
- **`Data/raw/` is on GitHub** (41d42aa, pushed): the `.gitignore` fix and `Data/raw/` are committed, so a fresh clone can run `build-panel`.
- **CT-a report check:** closed by Seth (2026-11-29); the `before_CT-a` PDF was deleted, not committed.
- **Live (G-5):** https://01a2296d-9a8e-4945-0db3-c7cd10cc256e.share.connect.posit.cloud/; redeploy with `scripts/deploy_connect_cloud.sh` (a push does not redeploy).
- **Next action:** Seth: open the live app from the website and click through Basins and Event Study.
- **Environment note:** sessions may run on Seth's Mac (darwin; project `.venv` with GUDHI 3.13) or in the Linux VM; check
  `uname`. The 2026-11-29 session ran on the Mac; local `main` matched GitHub (41d42aa) before its commit. The 2026-11-25 session ran on the Mac. The 2026-11-20 session was the VM, where most of `Data/derived` could not be read because iCloud had evicted it (§9).

## 2. Read these first, in this order

1. `CLAUDE.md` — standing instructions, conventions, environment facts. Short. Binding.
2. `docs/PROGRESS.md` — phase checklist, "Where we left off", the single next action.
3. `docs/DECISIONS.md` — every decision with its reason. Read at least D11 (buffer ring), G0-3 (Connecticut), G4-a..c,
   P5-f (vineyard hop limit), P6-a..g (app design). Do not contradict a decision silently; add a dated entry to change one.
4. This manual, §4 and §6.
5. Only if needed: `docs/BUILD_PROMPT.md` (the original specification), `docs/METHODS.md` (derivations).

For meaning rather than mechanics: `Guides/02_ECONOMISTS_GUIDE_TO_TDA.md` (terms as the app uses them);
`Guides/06_MEMO_HOW_BASINS_ARE_BUILT.md` (how the Basins tab assigns counties, and why basins move).

## 3. How the system is put together (what a new state touches)

```
config/project.yaml  geographies:  "state:XX": {type: state, state_fips: "XX", buffer: true}
        │
        ▼
tda-panel build-geo   → Data/derived/geo/state_XX/{vertices,edges,triangles}.parquet, display.geojson
tda-panel smooth      → Data/derived/smoothed/smoothed_{eb_global,eb_local}_w{1,2,3}_state_XX.parquet
tda-panel persist  ★  → Data/derived/diagrams/diagrams_state_XX_{sid}_w{w}.parquet
tda-panel basins      → Data/derived/basins/basin_{assignment,table}_state_XX_{sid}.parquet
tda-panel pairs       → Data/derived/pairs/{fixed_pairs,pair_panel}_state_XX.parquet
tda-panel vineyards   → Data/derived/{merge_trees,vineyards}/..._state_XX_{sid}_w{w}.parquet
tda-panel distances ★ → Data/derived/distances/{distances_state_XX_{sid}_w{w},robustness_complex_state_XX}.parquet
        │
        ▼
app/ reads Data/derived/ only. The Geography menu lists every geography in the config whose geo folder exists.
```

★ needs GUDHI. GUDHI has no Linux-aarch64 wheel, so it does **not** install in the project's shell on Seth's Mac (the VM
that `device_bash` runs in). Two ways to run ★ steps: (a) Seth runs them on the Mac with `uv run tda-panel ...` (his `uv`
environment has GUDHI); (b) stage the inputs into Claude's cloud workspace (x86-64, `pip install gudhi POT`), run there, and
copy the outputs back with `device_commit_files`. Everything else runs in the project's shell.

Facts that make this cheap:

- A state geography is **cut out of the cached US nerve** (`Data/derived/geo/_us/` via `geography.build_us_nerve`), so adding a
  state does not redo any geometry. `build-geo` for one more state takes seconds.
- Every pipeline command takes **`--geo`**: `all` (default), one id, a comma-separated list, or `states`. With anything but
  `all` the cross-geography markdown reports are not rewritten (they would lose the other geographies). On the Mac the whole
  §4 run for 48 states took about 5 minutes (smoothing 2 min, the rest under 1.5 min each).
- The app needs **no code change** for a new state. Labels come from `state.geo_label()` (USPS code from the FIPS); the Basins
  tab's State picker lists the new state's own basins as soon as `Data/derived/geo/state_XX/` and its basin files exist.
- The panel (`Data/interim/panel_county_year.parquet`) already holds every county in the country. No data step is needed.

## 4. Procedure: add state XX

Work in this order. Stop and tell Seth if any check fails; do not patch around a failed check.

**Step 0 — Preconditions (2 minutes).**
`git status` clean; `pytest -q` passes (98+ tests; 2 GUDHI modules skip in the project shell); read §6 for the state.

**Step 1 — Config.** Add one line under `geographies:` in `config/project.yaml`, next to California's:
```yaml
  "state:48": {type: state, state_fips: "48", buffer: true}   # on disk: Data/derived/geo/state_48/
```
Two-digit FIPS, quoted. Keep `buffer: true` unless Seth says otherwise (D11: a state analysed alone needs its out-of-state
neighbours, or every border county becomes an artificial edge of the map).

**Step 2 — Geography.** `cd src && python -m tda_panel.cli build-geo`. Read the line it prints for the new state and check:
- `V` = counties in the state + buffer counties; `betti_nerve=(1, 0)` (one component, no holes). If β0 > 1 the state has
  islands the nerve does not connect; see `geographies.islands` in the config and §6. If β1 > 0 there is a hole in the
  county map: find out why before going on (an enclave not absorbed into the buffer, or missing counties).
- `reports/adjacency_validation.md` is regenerated; skim the new state's section.

**Step 3 — Smoothing.** `python -m tda_panel.cli smooth --geo state:XX`. Check the printed line says `ML converged=True`.
`at_bound=True` means the prior variance hit zero (too few counties or no variation): the surface is then flat and the state's
diagrams will be nearly empty. Tell Seth; do not "fix" it.
*Note:* the EB prior is re-estimated **within the state geography** (state + buffer), not borrowed from the nation. A county's
smoothed rate in `state:XX` therefore differs slightly from its value in `national_conus`. This is by design (P2) and is the
first thing to say when Seth asks why a number differs between the two views.

**Step 4 — Diagrams ★.** `tda-panel persist --geo state:XX` (Mac or cloud). Check the printed median number of finite H0
classes per diagram is plausible: roughly one per 7–10 counties (California: 58 counties, about 7).

**Step 5 — Everything downstream (project shell, no GUDHI).**
```bash
python -m tda_panel.cli basins      # 4 snapshots per geography and EB method
python -m tda_panel.cli pairs       # fixed pairs from the 2012-2014 diagram; small states may have 0-5 pairs
python -m tda_panel.cli vineyards   # also re-checks union-find against every stored GUDHI diagram, new state included
```
`vineyards` raising `AssertionError: union-find and stored diagram disagree` means Step 4's output is stale relative to
Step 3's (re-run Step 4), or a real bug. Do not suppress it.

**Step 6 — Distances ★.** `tda-panel distances` (Mac or cloud). With two or more states built, state × state distances
become meaningful; they are **not implemented** (see §8). Do not fake them.

**Step 7 — Tests.** `pytest -q`. The data-backed tests are parametrised on `national_conus` and `state:06` only. Add the new
state to the `parametrize` list in `tests/test_app.py::test_store_tables_agree_with_each_other` if Seth will keep it.

**Step 8 — Look at it.** Claude can see the app: stage `app src config tests Data/derived Data/reference/ehe_phase1.csv` as one
tarball into the cloud workspace, `shiny run shiny-tda-app.py --port 8765`, drive it with Playwright
(`executable_path="/usr/bin/google-chrome"`, `--no-proxy-server`). Minimum check for a new state: select it; Map ↔ Diagram
shows a coloured map fitted to the state; click a diagram point and a county; open Basins, Vineyard, Distances, Merge Tree.
No red error boxes; the server log has no traceback. Then ask Seth to open it on the Mac.

**Step 9 — Record.** Update §7 (table), §1 and §9 of this manual; `docs/PROGRESS.md`; commit
(`git add config app src tests docs Guides reports` — never `Data/`).

## 5. What a state view can and cannot show

- **Works per state:** Map ↔ Diagram, Basins, Data & Noise, Vineyard, Distances, Merge Tree.
- **National only, by design:** Event Study, the wild bootstrap and the parametric bootstrap. The fixed-pair regression needs
  many pairs and treated clusters; a state has a handful. The Event Study tab says so when a state is selected.
- **The buffer is context, not content.** Buffer counties are in the complex so that border counties have neighbours; classes
  whose peak is a buffer county are dropped from diagrams, vineyards and tables. A basin can have its peak in the buffer
  (San Bernardino drains to Clark County, NV in 2016–2019): that is a finding, not a bug.
- **Small states have almost no topology.** With n counties expect about n/8 finite classes. Delaware (3 counties), Rhode
  Island (5) and DC (1) will show an essential class and little else. Say so before building them.

## 6. States with special status

| State | Status | Why / what it means |
|---|---|---|
| AK (02), HI (15) | **Out (S-a)** | Not EHE jurisdictions; no land neighbour in another state (empty buffer); Hawaii's counties are islands, so any topology would come from the `islands` policy. Rows stay in the panel. |
| CT (09) | Built (S-b, CT-a) | Nine planning regions + buffer. About one in-state H0 class per year (9 units). Regions are TIGER 2024 polygons meeting 2020 neighbours: `complexes.build_nerve` accepts slivers ≤ 9 m² and triple junctions within 20 cm at that seam only; contacts match the Census 2025 adjacency file (test). |
| DC (11) | Built (S-c) | Quasi-state, one county, + 4 buffer counties (MD, VA). One class per year (the essential class, peak = DC); 0 fixed pairs. |
| PR (72) | Not built | Only San Juan is an EHE jurisdiction; not contiguous. Same reasoning as S-a would apply; ask Seth. |
| AL, AR, KY, MS, MO, OK, SC | Built | EHE **rural states**: the whole state is treated, no within-state contrast. |
| Small states (DE, RI, NH, VT, …) | Built | Few classes; with n counties expect about n/8 finite classes. |

## 7. State status (update after every state)

| Geography | Status | Date | Notes |
|---|---|---|---|
| National (lower 48, CT as one vertex) | built | 2026-11-12 | 3,101 vertices, 9,208 edges |
| California (06) | built | 2026-11-12 | 58 counties + 17 buffer; about 7 finite H0 classes per year |
| 47 other contiguous states + DC | built | 2026-11-15 | all β = (1, 0), no islands; Texas: 254 + 33 buffer, about 41 finite H0 classes per year |
| AK, HI | out (S-a) | 2026-11-15 | |

EB prior fits flagged at smoothing (2026-11-15; `priors_w*_state_XX.parquet`): at the bound (prior variance 0):
MT diagnoses w1 2017 and 2022; ND diagnoses w1 2014, w2 2013, w3 2014; WY diagnoses w1 2019, w2 2010 and 2020.
Not converged: MA prevalence w1 2014; NE diagnoses w2 2014; NV prevalence w3 2011; NC prevalence w3 2015; RI diagnoses
w1 2009; WA prevalence w3 2023; WY diagnoses w3 2011. National and California: none.

## 8. Known gaps a future session may be asked to close

- **State × state distances** (build prompt Phase 5): undefined until several states exist, and it needs a decision on what is
  compared (each state's own diagram from its own geography, centered by its own median). Ask Seth before designing it.
- **Cross-geography reports** (`adjacency_validation`, `basin_snapshots`, `vineyards`, `distances`): a full `--geo all` run would
  regenerate them for 50 geographies; they would be long. Decide a per-state layout first.
- **Windows 2 and 3 for the bootstraps and the event study**: only the annual national run exists.
- **BYM2** surfaces exist for three windows only (short Stan runs, robustness only); no diagrams are stored for them.
- **Obs-status transitions view** (G0-8) is not in the Data & Noise tab.
- **Albers projection**: maps are web-Mercator (P6-a). Possible by pre-projecting the display polygons.
- **Prison-county reading of small peaks**: unverified; nothing may assert it.

## 9. Things that have bitten before

- **Seth's Mac drops off the bridge** mid-session. Keep work restartable; never assume a `device_bash` call ran. A fresh
  `git status` on the device is the source of truth.
- **The cloud workspace restarts and kills background jobs.** Run long jobs in the foreground in chunks under ~9 minutes, or
  make them resumable (the parametric bootstrap caches each replicate in `Data/interim/bootstrap_cache/`).
- **`rm` and git need delete permission** in the mounted folder: ask once per session (`device_request_delete_permission`).
- **macOS is case-insensitive:** always write `Data/`, never `data/`.
- **`.pth` files and the editable install:** `shiny-tda-app.py` puts `app/` and `src/` on the path itself. If `uv run tda-panel` fails with
  `ModuleNotFoundError: tda_panel`, use `cd src && uv run python -m tda_panel.cli <command>`.
- **GUDHI distances want points above the diagonal.** Stored classes are (birth, death) with birth ≥ death; `distances.distance`
  swaps the columns. Passing them unswapped returns 0 without an error.
- **`table.cell_selection()` re-fires with a stale row number** when a DataGrid's data changes. Read clicks with
  `_map.clicked_rows(input, "<table id>")`.
- **A pandas column turns `None` into `NaN`.** Anything used as a dictionary key (parents in the merge tree) must stay in a
  Python list or an `object` Series.
- **Signs.** Stored classes are superlevel: birth ≥ death, persistence ≥ 0. Only `filtrations.py` negates anything. If a
  persistence is ever negative, a sign was flipped twice or not at all.

- **Mixing polygon vintages breaks exact predicates.** Two vintages draw a shared state line centimetres apart: slivers
  overlap (fatal in `build_nerve`) and triple junctions miss (spurious β1). Clipping one to the other's outline is worse
  (unstable overlay). Use the raw polygons plus the seam tolerances, and check β = (1, 0) and the Census adjacency file.
- **Empty tables lose their dtypes.** A state with no in-state class (CT) or no fixed pair (CT, DC) gives an empty frame whose
  `.map()` results are string-typed, and arithmetic on them fails. Cast with `.astype(float)` (done in `fixed_pairs.define_pairs`
  and `Store.classes`).

- **iCloud evicts files from this folder.** With "Optimize Mac Storage", files not opened lately live only in iCloud; the VM
  shell then fails to read them ("Resource deadlock avoided"; tar and pandas both fail). `device_stage_files` downloads them
  (it reports `hydrated`), and anything run on the Mac downloads them on first read.

## 10. Log (one line per message that changed the project; newest last)

- 2026-11-12 — Phase 6 core slice: Map ↔ Diagram, Basins, Data & Noise; WebGL maps (P6-a).
- 2026-11-13 — Seth's click-through passed; play interval 3 s; basin definition on the Basins tab.
- 2026-11-13 — `UNION_FIND_MODE: claude_implements`; union-find, merge trees, vineyards, Vineyard tab; stale-row-selection fix.
- 2026-11-13 — Event-study script extended; Event Study tab; option (c) recorded (P5-n).
- 2026-11-13 — Wild cluster bootstrap and parametric bootstrap in Python (P5-o..q).
- 2026-11-13 — Phase 5 closed: distances and robustness (P5-r, P5-s). Phase 6 closed: Distances, Merge Tree, Methods tabs;
  geography labels made generic. Phase 7: README, METHODS §1 and §6, five guides in `Guides/`. This manual created.
- 2026-11-15 — Basins tab asks for a state first; national basins clipped to each lower-48 state and DC (P6-l); tests added.
- 2026-11-15 — S-a..c: AK and HI out; all 47 other contiguous states and DC built with buffers (`--geo` on every command;
  empty-table fixes; prior-fit warnings in the app; Basins picker notes).
- 2026-11-15 — P6-m: bold state border on every state map (layout layers); CT old-county vs planning-region data checked.
- 2026-11-15 — CT-a: Connecticut planning regions replace the supervertex everywhere (2 Census downloads); national, CT, MA, NY,
  RI rebuilt; event study, wild and parametric bootstrap re-run; `--reports` flag; stale-surface guard in the app.
- 2026-11-15 — `Guides/06_MEMO_HOW_BASINS_ARE_BUILT.md` + `Guides/figures/basins_fig{1,2}_*.png`: basin memo (docs only).
- 2026-11-19 — Git remote `origin` = https://github.com/seth-meyer/TDA-EHE.git (added; first push is Seth's, from the Mac).
- 2026-11-19 — G-1: `Data/raw` committed; `Data/derived` and the reference shapefiles published as release `data-v1` assets; README rewritten.
  git in the VM shell crashed twice (Bus error) on this iCloud-synced folder and deleted tracked files once: run git in Seth's Terminal.
- 2026-11-20 — P6-n: map zoom 1:1 to 3x and pan a quarter-window past the frame, on every map (`app/map_limits.py`; the STI Forecasting rule).
- 2026-11-25 — App entry point renamed `app/app.py` → `app/tda-app.py` (Seth); all references updated; `.venv` rebuilt after the move to `~/Workshop`.
- 2026-11-28 — L-1: `LICENSE` (MIT) for code; CC BY 4.0 for derived data and docs; README "Status and licence" and `pyproject.toml` `license` updated. Committed and pushed from a cloud clone; flagged that `Data/raw/` was never committed (G-1).
- 2026-11-29 — G-2: GitHub repo renamed `TDA-EHE` → `Shiny-TDA` (Seth); `origin` re-pointed on the Mac; README, CLAUDE.md, DECISIONS updated.
- 2026-11-29 — G-3: primary repo moved to `Shiny TDA/` (clone + `Data/`); data release `tda-ehe/v1.0.0` published to R2 and verified file by file; `app/data_access.py` (local/remote), root `app.py`, `requirements.txt` (`app` group), `scripts/data_release.py`, `docs/DEPLOYMENT.md`; CT-a check closed.
- 2026-11-29 — G-4: project renamed Shiny-TDA; entry point `shiny-tda-app.py` at the root (no `app.py`); folder `Shiny-TDA/`; data release republished as `shiny-tda/v1.0.0`; `tda_panel` package kept.
- 2026-11-29 — G-5: deployed to Posit Connect Cloud with rsconnect-python (CLI); `.python-version` 3.12; navbar title Shiny-TDA; website links the app.
- 2026-12-23 — `docs/METHODS.md` §6 and §6b: pair and cluster counts, wild bootstrap p-values and noise figures brought up to the stored CT-a results (453 pairs, 48 clusters). Text only; no code, data or finding changed. Guides 02, 03 and 05 still quote the pre-CT-a numbers.
