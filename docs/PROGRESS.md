# Progress

## Phase checklist
- [x] **Phase 0 — Setup and inventory** (2026-11-11) — Gate 0 passed (DECISIONS G0-*)
- [x] **Phase 1 — Canonical panel and geography** (2026-11-11) — 3,213 counties x 17 years x 2 indicators; `national_conus`
      (3,101 vertices, CT supervertex) and `state:06` (58 + 17 buffer); both nerves have beta = (1, 0)
- [x] **Phase 2 — Smoothing and noise** (2026-11-12) — global and local EB, windows 1-3; BYM2 in Stan for three windows only
- [x] **Phase 3 — Persistence core** (2026-11-12) — GUDHI diagrams (H0 + H1); union-find `superlevel_h0` (2026-11-13)
- [x] **Phase 4 — Spike report** (2026-11-12) — Gate 4 decisions G4-a..c
- [x] **Phase 5 — Panel dynamics** (2026-11-13)
  - [x] 5a fixed pairs and pair panel · 5b merge trees and vineyards · 5c wild cluster bootstrap and parametric bootstrap
  - [x] 5d distances (year x year) and robustness to the complex (flag, rook)
  - [ ] not done, recorded in P5-r/s: state x state distances (one state exists); positive shared-boundary thresholds
- [x] **Phase 6 — Shiny for Python app** (2026-11-13) — Map <-> Diagram, Basins, Data & Noise, Vineyard, Distances,
      Event Study, Merge Tree, Methods
  - [x] Seth's click-through of the core slice (11/11); Seth has looked at Vineyard and Event Study
  - [ ] Seth has NOT yet seen Distances, Merge Tree or Methods on the Mac (Claude checked them in headless Chrome)
  - [ ] not built: obs-status transitions view (G0-8); map link from the Merge Tree tab
  - [x] Basins tab asks for a state first (P6-l, 2026-11-15); each state opens on its own state + buffer basins.
  - [x] Map zoom 1:1 to 3x and pan near the geography on every map (P6-n, 2026-11-20; the STI Forecasting rule).
- [x] **Connecticut planning regions (CT-a, 2026-11-15)** — replace the supervertex everywhere; event study re-run
- [x] **States (2026-11-15)** — all 48 contiguous states + DC built with buffers (S-b, S-c); AK and HI out (S-a)
- [x] **Phase 7 — Docs and handoff** (2026-11-13) — README, METHODS complete, Rosetta, `Guides/` (five documents)

## Where we left off (2026-11-28)
- **Licences (L-1):** `LICENSE` (MIT) added for code; derived data and docs are CC BY 4.0 (README "Status and licence",
  `pyproject.toml` `license`, DECISIONS L-1). Committed and pushed from a cloud clone of the GitHub repo, not the VM.
- **`Data/raw/` is not on GitHub.** G-1 says it is committed and the README says it is in the repository, but the committed
  `.gitignore` still ignores it. The Mac has an uncommitted `.gitignore` that fixes this; `Data/raw/` is untracked there.
- **App renamed** `app/app.py` → `app/tda-app.py` (Seth); every reference updated (README, CLAUDE.md, Rosetta, BUILD_PROMPT
  and its root copy, continuance manual, `tests/test_app.py`, the app's docstring). Project moved to `~/Workshop/...`; the
  `.venv` launchers pointed at the old `~/Desktop/...` path and were rebuilt (`uv sync --reinstall`). Full suite on the Mac: 432 pass.
- **P6-n:** every map zooms out no further than 1:1 (its geography, buffer included, just fits the window), in at most 3x,
  and pans only a quarter-window past the 1:1 frame (`app/map_limits.py`, `plots.base_map` meta). Checked in headless Chrome
  for national, CA and RI on all three map tabs. 2 tests added to `tests/test_app.py`.
- The full suite was not run this session: the VM shell cannot read files iCloud has evicted from the Mac (most of
  `Data/derived`), so only `tests/test_app.py` ran, in the cloud on staged copies (25 pass; the 5 that fail there need data
  that was not staged). P6-n and the rename were committed and pushed as d477550.
- Carried from 2026-11-15: CT-a done (national, CT, MA, NY, RI rebuilt; event-study finding unchanged, post-period p = 0.46);
  national BYM2 and the Phase 4 spike report not redone. Seth had not yet confirmed the CT-a report comparison.

## Next action
**Seth, in Terminal on the Mac:** pull the licence commit, then commit the `.gitignore` fix with `Data/raw/` and push:
`git pull && git add .gitignore Data/raw && git commit -m "G-1: commit Data/raw (the .gitignore still excluded it)" && git push`

## Open questions for Seth
- CT-a report check (the 2026-11-15 next action): does `reports/event_study_fixed_pairs_w1.pdf` read as expected next to
  `reports/event_study_fixed_pairs_w1.before_CT-a.pdf`?
- Re-run national BYM2 (Stan) on the new vertex set, or drop BYM2 for national?
- CT region populations before 2020 hold 2020–24 shares fixed; refine with town-level Census estimates (a download)?
- Regenerate the cross-geography reports for all 50 geographies, and in what layout?
- Does the memo go to Adams as written (read Guides/02 Part A, then Guides/03)?
- Does the memo's AI-assistance note say what you want it to say?
- Vineyard hop limit (P5-f): keep 2?
- Extend the parametric bootstrap to 3-year windows (the proposal's most important open item)?
- Which state next, if any (see the continuance manual, section 6, for states that need a decision first).
- Prison-county reading of small peaks: unverified, parked.
