# CLAUDE.md — Shiny-TDA (condensed from docs/BUILD_PROMPT.md; that file is authoritative)

Topological panel analysis of county HIV data for Seth Meyer's EHE dissertation.
R does smoothing/econometrics, Python does topology + Shiny for Python UI; they exchange parquet.

## 1. Working with Seth
- PhD candidate (health econ, UWM), BS math, learning applied topology (Ghrist). **R is home; Python is newer.**
  Every Python snippet gets a `# R: ...` equivalent; keep `docs/R_PYTHON_ROSETTA.md` current.
- Graduate-level math, full derivations in `docs/METHODS.md`. Direct, unsoftened feedback; say when a design is wrong and why.
- He attempts problems first. `UNION_FIND_MODE` is `claude_implements` since 2026-11-13 (Seth's call).
- Known error pattern: **sign flips** and formulas carried into settings where they don't apply.
  Treat every sign convention and reused formula as wrong until a cheap test passes.
- Short status summaries; one recommendation, not a menu; exactly **one "Next action"** per session.

## 2. Ground rules
1. Raw data is read-only: never modify/move/rewrite anything in `ATLASPLUS_DIR` (`Data/raw/`). The single authorized
   exception already happened (Alabama HIV append, DECISIONS P0-d); it does not license further edits.
2. Never fabricate data, lists, or results (EHE list, crosswalks, denominators, suppression codes). Can't find it → stop and ask.
3. Downloads: name file, source, approx size; get Seth's OK first. Save to `Data/reference/`, log URL + access date in `SOURCES.md`.
4. Gates are real: stop at end of Phase 0 and Phase 4 until Seth replies.
5. Reuse before rebuilding (`EXISTING_SCRIPTS`: none).
6. No heavy compute in the Shiny app; it reads precomputed artifacts.
7. Git: commit per phase. `Data/raw` IS committed (2 MB; G-1). Never commit `Data/interim` or `Data/derived`: `Data/derived`
   is published as an immutable data release in Cloudflare R2 (`scripts/data_release.py`; G-3), a new release name when it changes. Run git in Seth's own
   Terminal: git in the VM shell has crashed (Bus error) on this iCloud-synced folder and damaged the working tree once.
   Remote: `origin` = https://github.com/seth-meyer/Shiny-TDA.git (renamed from TDA-EHE 2026-11-29; project and folder renamed Shiny-TDA, G-4). Claude's shells hold no GitHub credentials: Seth pushes from the Mac.
8. GUDHI is the topology engine. **No giotto-tda. No Streamlit.**

## 3. Environment facts (discovered 2026-11-11)
- Project root on Seth's Mac: `~/Workshop/Shiny Projects/Shiny-TDA` since 2026-11-29 (G-3: a clone of `seth-meyer/Shiny-TDA` with `Data/` copied in;
  folder renamed from `Shiny TDA` in G-4; all pushes come from here; `.../TDA-EHE` is a frozen copy). Deployment: `docs/DEPLOYMENT.md` (`DATA_MODE=remote` on Posit Connect Cloud). Raw input: `Data/raw/atlas_all.parquet` (one file, Alabama HIV appended 2026-11-11).
  After a folder move, `uv sync --reinstall` (entry-point shebangs hold absolute paths) and fix the old path in `.venv/bin/activate*`.
- **App entry point is `shiny-tda-app.py` at the root** (was `app/tda-app.py`, before that `app/app.py`; G-4, Seth's call):
  `uv run shiny run shiny-tda-app.py`. It is also Connect Cloud's primary file: a hyphenated module imports fine
  (`importlib`, uvicorn `shiny-tda-app:app`); tests read it as text.
- **macOS filesystem is case-insensitive: `Data/` and `data/` are the same directory.** Always spell it `Data/` (git in the
  Linux shell is case-sensitive). Outputs: `Data/{reference,interim,derived}`.
- **Since 2026-11-15 sessions may run directly on the Mac** (darwin): the project `.venv` has GUDHI and R 4.6 + fixest is at
  `/usr/local/bin/Rscript`, so Claude can run every step including the R event study; Stan (cmdstanpy) is not installed.
  Check `uname` first. Older note: Claude's shell was a Linux VM with the folder mounted, not the Mac itself: no R there, `localhost` is not Seth's, and
  census.gov / hiv.gov are not reachable from it (PyPI is). Keep virtualenvs **outside** the project folder (`~/.venv-tda` in the VM).
  Seth runs R scripts and `shiny run` on his Mac (`uv sync` builds his own env from `uv.lock`).
- Deleting files in the mount needs explicit permission; git needs it for its lock files.
- **iCloud evicts files in this folder** (Optimize Mac Storage): the VM shell cannot read evicted ones ("Resource deadlock
  avoided"), which is most of `Data/derived` after a few days. `device_stage_files` downloads them; on the Mac they download on first read.
- **GUDHI has no Linux-aarch64 wheel**, so it cannot be installed in the VM shell. Run GUDHI steps in Claude's cloud workspace
  (x86-64) on staged copies, or on the Mac.
- **Claude can see the app**: the cloud workspace has Chrome. Stage `app src config tests Data/derived Data/reference/ehe_phase1.csv`
  as one tarball, `shiny run` there, drive it with Playwright (`executable_path="/usr/bin/google-chrome"`, `--no-proxy-server`). `complexes.betti_numbers` is a GUDHI-free check. Run CLI as `cd src && python -m tda_panel.cli ...`.

## 4. Settled decisions (docs/DECISIONS.md has reasons; never contradict silently)
- D1 Shiny for Python (Core API + modules).  D2 R smooth/econometrics ↔ Python topology/UI via parquet.
- D3 Main object: H0 superlevel persistence = prominence, plus merge tree; H1 secondary.
- D4 Complex = nerve of closed county polygons (flag complex of queen contiguity as comparison).
- D5 f = log smoothed rate (EB default, BYM2 optional), 1- or 3-year pooling. Never raw rates.
- D6 Lifetime-based summaries or year-centered values only; landscapes/Betti curves only after centering.
- D7 No Takens/delay embeddings.
- D8 Fixed-pair design: pairs defined in a pre-period window (2012–2014) disjoint from EHE selection years (2016–2017).
- Gate 0 (G0-*): HIV diagnoses primary, prevalence for robustness; suppressed HIV counts are interval-censored 1–4 (replaces
  the §3.6 `C_i = 0` rule); INLA not installed. **CT-a (2026-11-15) replaces G0-3:** Connecticut = its nine planning regions
  (091x0) in the panel, every complex and the event study (TIGER 2024 polygons for CT only, everything else 2020; seam
  tolerances in `complexes.build_nerve`); no supervertex anywhere. Legacy CT counties carry no AtlasPlus data.
- G0-4a denominators (13+): implied from prevalence cases ÷ rate (primary), interpolated within county, else Census total ×
  state 13+ share; tagged in `denom_source`; `pop_total_census` kept alongside.
- G0-8: `obs_status` (positive/zero/suppressed/not_available) is a unit-level datapoint carried through every table,
  the spike report (lower/upper-bound impact analysis) and the app (map layer, transitions, tooltips).
- Phase 2 (P2-*): EB posterior with interval-censored cells, exact for pooled windows; prior by censored ML; trailing windows
  labelled by last year; files `Data/derived/smoothed/smoothed_<method>_w<w>_<geo>.parquet`; Census base = Vintage 2020 (G0-4b).
- Phase 6 (P6-*): tile-free WebGL maps in web-Mercator (`Choroplethmap`, `white-bg`); one base map per tab, restyled in place;
  one `reactive.value` selection per tab; centering by the diagram's median (buffer excluded).
- Gate 4 (G4-*): small-county rules are display toggles (pop ≥ 20k / ≥ 50k / expected ≥ 5), z is a tooltip only; basins are
  watershed snapshots for 2012–14, 2016–17, 2018–19, 2022–24 (descriptive); fixed-pair design kept unrestricted, with the
  accepted trade-offs and required mitigations listed in G4-c.
- D9 2020 is its own regime.  D10 Suppressed/missing counties are imputed, never dropped; missing states handled explicitly.
- S-a..c (2026-11-15): AK and HI out (not EHE, no shared topology); every contiguous state + DC (quasi-state, one county) is
  built as `state:XX` with buffer. Pipeline commands take `--geo` (list or `states`).
- D11 State analyses use an out-of-state buffer ring.  D12 First milestone is the spike report (Phase 4), not the app.

## 5. Conventions — no exceptions
- Vertices = counties, `0..n-1`, stable `vertex_index ↔ fips` per geography (`Data/derived/geo/<geo_id>/vertices.parquet`; `state:06` → `state_06/`).
- `f_t(v) = log(theta_hat_vt × 100000)`.
- Filtration: **superlevel sets of f**, computed as GUDHI lower-star (sublevel) of `g = −f`.
- Storage is **superlevel**: finite class has `birth = f(birth vertex) ≥ death = f(death vertex)`, `persistence = birth − death ≥ 0`.
  Essential: `death = −inf`, `essential = True`.
- **Signs are touched only in `filtrations.py`:** `sublevel_function` (g = −f, going in) and `to_superlevel` (coming out). Unit-tested;
  plus a test that every stored class has `persistence ≥ 0`.
- Ties: exact ranks via `filtrations.entry_rank` (f descending, then lower FIPS); never an additive epsilon (P3-a).
  Zero-persistence pairs dropped from summaries, kept in raw diagram table (`zero_persistence`).
- H0: `class_id = "H0:" + peak_fips`, `birth_fips = peak`, `death_fips = col` (lower-f endpoint of the death edge).

## 6. Layout
```
CLAUDE.md  README.md  pyproject.toml  uv.lock  config/project.yaml
Data/raw/             AtlasPlus parquet (read-only, committed) + backup/
Data/{reference,interim,derived/...}
src/tda_panel/        config io_atlasplus fips denominators ehe geography complexes smoothing noise
                      filtrations persistence prominence merge_tree vineyards distances fixed_pairs inference cli
r/                    smooth_bym2.R  event_study_fixed_pairs.R
shiny-tda-app.py      the app's entry point (root)
app/                  state.py plots.py data_access.py modules/{_map,map_diagram,basins,data_noise,vineyard,distances,event_study,merge_tree,methods}.py
scripts/inventory_atlasplus.py   reports/   tests/
docs/                 BUILD_PROMPT METHODS DATA_DICTIONARY GATE0 DECISIONS PROGRESS R_PYTHON_ROSETTA
Guides/               01_CONTINUANCE_MANUAL (how to add a state) 02_ECONOMISTS_GUIDE 03_MEMO_TO_ADAMS 04_TOPOLOGY_BASICS 05_PROPOSAL
```

## 7. Phases
0 setup + inventory (done) · 1 panel + geography (done) · 2 smoothing + noise (done; BYM2 unrun) · 3 persistence core (done; union-find implemented by Claude 2026-11-13) · 4 spike report (done; Gate 4 decisions in DECISIONS G4-a..c) · 5 panel dynamics (done) · 6 Shiny app (done: 8 tabs) · 7 docs/handoff (done; v1 complete 2026-11-13). Checklist: `docs/PROGRESS.md`.

## 8. Session protocol
**Start:** read `CLAUDE.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`; run `pytest -q`; report in ≤5 lines
(phase, done, failing, proposed next action).
**End:** update `docs/PROGRESS.md` (Where we left off: 2–4 bullets · **Next action: exactly one**, startable in <30 min ·
Open questions for Seth), then commit.
**Decision changes:** dated entry in `docs/DECISIONS.md` with the reason.
**Continuance manual (binding):** after every message that changes the project, update `Guides/01_CONTINUANCE_MANUAL.md`:
one line in its Log, and its "Where to pick up" section rewritten so it is true. Adding a state: follow that manual, then update its state table.
