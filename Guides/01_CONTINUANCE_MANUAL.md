# Continuance Manual — extending TDA-EHE to the other 49 states

**Audience:** Claude (Opus 5.5 or later) working with Seth Meyer in a new session.
**Goal:** Seth can pick any state in the app's Geography menu and inspect it with every tab. California is the only state built
so far. **Add states only when Seth names them.** Never batch-build states he has not asked for.

> **Maintenance rule (binding).** This manual is a living document. Update it **after every message in which anything about
> the project changed**: add one line to §9 (Log), and rewrite §1 (Where to pick up) so it is true again. If you used this
> manual to add a state, also update the table in §7 and any step in §4 that turned out to be wrong or incomplete. A session
> that changes the project and leaves this file stale has not finished. `CLAUDE.md` §8 repeats this rule.

---

## 1. Where to pick up (rewrite this section every time)

*As of 2026-11-15.*

- **Built:** `national_conus` and `state:06` (California), end to end: panel, geography, smoothing, diagrams, basins, fixed
  pairs, merge trees, vineyards, distances, and all eight app tabs.
- **Basins tab by state (P6-l, 2026-11-15):** the tab asks for a state first. Every lower-48 state and DC is shown from the
  stored national basins cut at the state line (`national_conus@XX`, no computation). California also has its own
  state + buffer basins and opens on them. A state built later with §4 gets the "own" source automatically.
- **Not built:** state + buffer geographies for every state except California. Seth asked (2026-11-15) to be told before they
  are run; he has been told and has not yet answered.
- **Next action:** wait for Seth's answer on running §4 for the other states (and his calls on AK, HI, CT, DC in §6).
- **Environment note (2026-11-15):** this session ran directly on Seth's Mac (darwin), where the project `.venv` imports
  GUDHI 3.13, so ★ steps can run here; `localhost:8765` was Seth's own machine. Check `uname` before assuming the VM of §3.

## 2. Read these first, in this order

1. `CLAUDE.md` — standing instructions, conventions, environment facts. Short. Binding.
2. `docs/PROGRESS.md` — phase checklist, "Where we left off", the single next action.
3. `docs/DECISIONS.md` — every decision with its reason. Read at least D11 (buffer ring), G0-3 (Connecticut), G4-a..c,
   P5-f (vineyard hop limit), P6-a..g (app design). Do not contradict a decision silently; add a dated entry to change one.
4. This manual, §4 and §6.
5. Only if needed: `docs/BUILD_PROMPT.md` (the original specification), `docs/METHODS.md` (derivations).

For meaning rather than mechanics: `Guides/02_ECONOMISTS_GUIDE_TO_TDA.md` (terms as the app uses them).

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
- Every pipeline command **loops over all geographies in the config**. Adding a state and re-running a command recomputes the
  existing geographies too (national included). That is slow-ish but safe and idempotent. `smooth` and `persist` accept
  `--geo state:XX` to do one geography; the others do not (add the option if the loop becomes a nuisance; it is a small change).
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
tarball into the cloud workspace, `shiny run app/app.py --port 8765`, drive it with Playwright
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

## 6. States that need thought before they are built

| State | Issue | What to do |
|---|---|---|
| CT (09) | No usable county panel (planning regions replaced counties; G0-3). In every geography CT is one supervertex. | `state:09` would be a single vertex plus buffer. Do not build it; tell Seth why. |
| AK (02), HI (15) | Not in `national_conus`. No land neighbours, so `buffer: true` adds nothing; Hawaii's counties are islands. | Check `geographies.islands` policy (`connect_nearest`) and the printed `islands=` count at Step 2. Ask Seth how he wants island counties connected before trusting any class. |
| DC (11) | One county. | Nothing to compute. Its place is inside `state:24` or `state:51` as a buffer county, or in the national view. |
| PR (72) | Only San Juan is an EHE jurisdiction; check that the panel has municipio rows for the indicator before building. | Inspect `Data/interim/panel_county_year.parquet` for state 72 first. |
| AL, AR, KY, MS, MO, OK, SC | EHE **rural states**: the whole state is treated. | Fine to build and inspect. There is no within-state treated/untreated contrast; the EHE overlay outlines every county. |
| VA (51) | Independent cities are county-equivalents, many tiny, some enclaved. | Expect many small polygons and point contacts; check β1 = 0 at Step 2 and read the adjacency report. |
| Any state | Boundary changes are handled by `Data/reference/fips_crosswalk.csv` (target vintage 2020). | If Step 2 or 3 reports unmapped or missing FIPS, stop and ask; never invent a crosswalk row (ground rule 2). |

## 7. State status (update after every state)

| State | FIPS | Status | Date | Notes |
|---|---|---|---|---|
| National (lower 48, CT as one vertex) | — | built | 2026-11-12 | 3,101 vertices, 9,208 edges |
| California | 06 | built | 2026-11-12 | 58 counties + 17 buffer; about 7 finite H0 classes per year |
| all others | | not built | | add a row when Seth asks for one |

## 8. Known gaps a future session may be asked to close

- **State × state distances** (build prompt Phase 5): undefined until several states exist, and it needs a decision on what is
  compared (each state's own diagram from its own geography, centered by its own median). Ask Seth before designing it.
- **`--geo` option** for `basins`, `pairs`, `vineyards`, `distances` so one state can be added without recomputing the rest.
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
- **`.pth` files and the editable install:** `app/app.py` puts `src/` on the path itself. If `uv run tda-panel` fails with
  `ModuleNotFoundError: tda_panel`, use `cd src && uv run python -m tda_panel.cli <command>`.
- **GUDHI distances want points above the diagonal.** Stored classes are (birth, death) with birth ≥ death; `distances.distance`
  swaps the columns. Passing them unswapped returns 0 without an error.
- **`table.cell_selection()` re-fires with a stale row number** when a DataGrid's data changes. Read clicks with
  `_map.clicked_rows(input, "<table id>")`.
- **A pandas column turns `None` into `NaN`.** Anything used as a dictionary key (parents in the merge tree) must stay in a
  Python list or an `object` Series.
- **Signs.** Stored classes are superlevel: birth ≥ death, persistence ≥ 0. Only `filtrations.py` negates anything. If a
  persistence is ever negative, a sign was flipped twice or not at all.

## 10. Log (one line per message that changed the project; newest last)

- 2026-11-12 — Phase 6 core slice: Map ↔ Diagram, Basins, Data & Noise; WebGL maps (P6-a).
- 2026-11-13 — Seth's click-through passed; play interval 3 s; basin definition on the Basins tab.
- 2026-11-13 — `UNION_FIND_MODE: claude_implements`; union-find, merge trees, vineyards, Vineyard tab; stale-row-selection fix.
- 2026-11-13 — Event-study script extended; Event Study tab; option (c) recorded (P5-n).
- 2026-11-13 — Wild cluster bootstrap and parametric bootstrap in Python (P5-o..q).
- 2026-11-13 — Phase 5 closed: distances and robustness (P5-r, P5-s). Phase 6 closed: Distances, Merge Tree, Methods tabs;
  geography labels made generic. Phase 7: README, METHODS §1 and §6, five guides in `Guides/`. This manual created.
- 2026-11-15 — Basins tab asks for a state first; national basins clipped to each lower-48 state and DC (P6-l); tests added.
