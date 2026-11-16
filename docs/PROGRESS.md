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
- [x] **Connecticut planning regions (CT-a, 2026-11-15)** — replace the supervertex everywhere; event study re-run
- [x] **States (2026-11-15)** — all 48 contiguous states + DC built with buffers (S-b, S-c); AK and HI out (S-a)
- [x] **Phase 7 — Docs and handoff** (2026-11-13) — README, METHODS complete, Rosetta, `Guides/` (five documents)

## Where we left off (2026-11-15)
- **CT-a:** Connecticut's nine planning regions replaced the supervertex in the panel, every complex and the event study
  (TIGER 2024 polygons for CT only; seam tolerances in `build_nerve`; contacts match the Census 2025 adjacency file).
  Rebuilt national, CT, MA, NY, RI end to end; R event study, wild bootstrap (B = 9,999) and parametric bootstrap (B = 200)
  re-run on the Mac. Finding unchanged: post-period p = 0.46 (wild 0.59); noise floor 0.461; consecutive-year H0 distance 0.387.
- Every state map draws its border in bold (P6-m). 430 tests pass; CT, national, Basins and Event Study checked in Chrome.
- Not redone: national BYM2 (needs Stan; hidden in the app as stale); the Phase 4 spike report (dated milestone).

## Next action
**Seth:** open the app (`uv run shiny run app/app.py`), pick Connecticut in Map ↔ Diagram and Basins, and compare
`reports/event_study_fixed_pairs_w1.pdf` with your earlier version, kept as `reports/event_study_fixed_pairs_w1.before_CT-a.pdf`.

## Open questions for Seth
- Re-run national BYM2 (Stan) on the new vertex set, or drop BYM2 for national?
- CT region populations before 2020 hold 2020–24 shares fixed; refine with town-level Census estimates (a download)?
- Regenerate the cross-geography reports for all 50 geographies, and in what layout?
- Does the memo go to Adams as written (read Guides/02 Part A, then Guides/03)?
- Does the memo's AI-assistance note say what you want it to say?
- Vineyard hop limit (P5-f): keep 2?
- Extend the parametric bootstrap to 3-year windows (the proposal's most important open item)?
- Which state next, if any (see the continuance manual, section 6, for states that need a decision first).
- Prison-county reading of small peaks: unverified, parked.
