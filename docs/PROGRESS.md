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
- [x] **States (2026-11-15)** — all 48 contiguous states + DC built with buffers (S-b, S-c); AK and HI out (S-a)
- [x] **Phase 7 — Docs and handoff** (2026-11-13) — README, METHODS complete, Rosetta, `Guides/` (five documents)

## Where we left off (2026-11-15)
- Every contiguous state and DC has its own state + buffer geography, built end to end (S-b, S-c); Alaska and Hawaii are out
  by decision (S-a). 427 tests pass; DC, CT, ND, TX and CA checked in Chrome on the Mac, no errors.
- 15 of 4,800 EB prior fits flagged (small states; list in the continuance manual §7); the app warns on those surfaces.
- The cross-geography markdown reports still cover national + CA only.
- Every state map draws its state border in bold (P6-m). CT: AtlasPlus has planning-region data for all years, no
  old-county data (DECISIONS 2026-11-15).

## Next action
**Seth:** decide whether Connecticut's 9 planning regions replace the CT supervertex in every year and geography (needs a
download of planning-region polygons and population, which Claude will name and size before fetching).

## Open questions for Seth
- Keep CT (one supervertex, empty diagrams) in the Geography menu?
- Regenerate the cross-geography reports for all 50 geographies, and in what layout?
- Does the memo go to Adams as written (read Guides/02 Part A, then Guides/03)?
- Does the memo's AI-assistance note say what you want it to say?
- Vineyard hop limit (P5-f): keep 2?
- Extend the parametric bootstrap to 3-year windows (the proposal's most important open item)?
- Which state next, if any (see the continuance manual, section 6, for states that need a decision first).
- Prison-county reading of small peaks: unverified, parked.
