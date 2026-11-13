# Start-of-chat prompt — TDA-EHE, next step: the app's core slice

Attach or paste this file as the first message of a new chat, with the project folder connected
(`~/Desktop/Workshop/Shiny Projects/TDA-EHE`). It replaces re-reading the previous conversation.

---

You are continuing a project for Seth Meyer (economics PhD candidate; R is his home language, Python is newer).
**Before anything else, read these three files in the project folder and follow them:**
`CLAUDE.md` (standing instructions, conventions, environment), `docs/PROGRESS.md` (state, memo, next action),
`docs/DECISIONS.md` (every decision and its reason; G4-a..c and P5-a..e are the newest). Do not re-derive what they settle.
`docs/BUILD_PROMPT.md` is the full original specification; consult §6 Phase 6 for the app, not the whole file.

## Where things stand (2026-11-12)
Phases 0–4 and 5a are done and committed; 65 tests pass in the project's shell (2 GUDHI test modules skip there).
Built and on disk under `Data/derived/`: geography (`geo/`), smoothed surfaces (`smoothed/`), persistence diagrams (`diagrams/`),
watershed basin snapshots (`basins/`), fixed pairs and pair panel (`pairs/`). Reports are in `reports/`.

## The task for this chat: Phase 6 core slice, and only that
Build the Shiny for Python app's first vertical slice from existing artifacts (the app never computes anything heavy):
1. `app/state.py` — load derived artifacts once.  `app/plots.py` — pure Plotly figure builders with unit tests.
2. **Map ↔ Diagram** (the core linked view, `app/modules/map_diagram.py`): county choropleth of f (centered toggle) beside the
   persistence diagram (default: lifetime diagram, x = centered birth, y = persistence; toggle to birth–death). Clicking a diagram
   point selects its class and highlights peak (solid outline) and col (dashed) on the map; clicking a peak county selects its
   class. A prominence table synced to the selection.
3. **Basins** tab: the four watershed snapshots (2012–14, 2016–17, 2018–19, 2022–24), basin membership on the map, treated share.
4. **Data & Noise** tab: observation status (positive / zero / suppressed / not available) as a map layer with the year slider,
   plus the noise summary.
5. Sidebar: geography (`national_conus`, `state:06`), indicator, smoothing (`eb_global`, `eb_local`; BYM2 exists for three windows
   only), window, year, homology dimension, persistence threshold, EHE overlay, center-by-median toggle, and the
   **peak-rule toggle** (none / pop ≥ 20k / pop ≥ 50k / expected ≥ 5). The 2-sd score `z` is a tooltip, never a filter.
6. Banners: diagnoses ≠ incidence; 2020 is its own regime; imputed/suppressed/buffer flags in tooltips.
Leave Vineyard, Distances, Event Study and Merge Tree tabs as placeholders that say what they are waiting for.

## Constraints that will bite
- Claude cannot see the running app. Seth runs `uv run shiny run app/app.py` on his Mac and reports what he sees.
  So: unit-test `plots.py`, smoke-test server logic headlessly, and give Seth a short click-through checklist to confirm.
- The national display GeoJSON is 2 MB / 3,101 features: restyle an existing trace on year changes instead of rebuilding the figure.
- GUDHI does not install in the project's shell (Linux aarch64); the app must not import it at module load.
- Do not use Streamlit or giotto-tda. Add `# R:` equivalents and update `docs/R_PYTHON_ROSETTA.md`.
- Deleting files in the folder (which git needs) requires asking for delete permission once per session.

## Working rules to keep this cheap
- Work in large steps; keep tool output short (tail/grep, never dump files); do not restate these documents back.
- One status summary at the end, with exactly one "Next action"; update `docs/PROGRESS.md` and commit.
- Stop after the core slice and ask Seth to run the click-through before building further.

## Still open (do not block on these)
Remaining Phase 5 (vineyards, distances, bootstrap, robustness); Seth's union-find `prominence.superlevel_h0`;
confirming `ehe_start_year: 2020`; verifying the prison-county reading of small peaks; the 1–4 suppression rule vs AtlasPlus notes.
