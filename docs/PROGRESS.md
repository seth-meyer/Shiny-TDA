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
- [x] **Phase 7 — Docs and handoff** (2026-11-13) — README, METHODS complete, Rosetta, `Guides/` (five documents)

## Where we left off (2026-11-13)
- v1 is complete. Tests pass in the project shell (GUDHI modules skip there; they pass in Claude's cloud workspace).
- Finding (DECISIONS P5-k..s): no detectable EHE effect on prominence; the comparison county (col) is where the noise is;
  the national annual diagram's year-to-year movement is mostly below the count-noise floor (0.39 against 0.46).
- Direction (Seth): a descriptive topology of hotspots with the null reported in full: `Guides/05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md`.
- To add a state: `Guides/01_CONTINUANCE_MANUAL.md`.

## Next action
**Seth:** read `Guides/02_ECONOMISTS_GUIDE_TO_TDA.md` Part A (two pages), then `Guides/03_MEMO_TO_ADAMS.md`, and decide whether
the memo goes to Adams as written.

## Open questions for Seth
- Does the memo's AI-assistance note say what you want it to say?
- Vineyard hop limit (P5-f): keep 2?
- Extend the parametric bootstrap to 3-year windows (the proposal's most important open item)?
- Which state next, if any (see the continuance manual, section 6, for states that need a decision first).
- Prison-county reading of small peaks: unverified, parked.
