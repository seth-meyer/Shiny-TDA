# TDA-EHE — topological panel analysis of county HIV data

Persistent homology of smoothed county HIV diagnosis rates, 2008–2024, for the lower 48 states and California, with an
interactive explorer. Built for Seth Meyer's dissertation work on Ending the HIV Epidemic (EHE).

**Status (2026-11-13): v1 complete, Phases 0–7.** What it found is in `Guides/05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md`;
what to do next is in `docs/PROGRESS.md`.

## One-command setup (macOS)
```bash
cd ~/Desktop/Workshop/"Shiny Projects"/TDA-EHE
uv sync                      # R: renv::restore(). Builds .venv from uv.lock (Python 3.12)
```

## Run the app
```bash
uv run shiny run app/app.py          # then open the address it prints (http://127.0.0.1:8000)
```
The app reads `Data/derived/` only and computes nothing heavy. Tabs: Map ↔ Diagram · Basins · Data & Noise · Vineyard ·
Distances · Event Study · Merge Tree · Methods.

## Rebuild everything (in this order)
★ = needs GUDHI (installs on the Mac through `uv`; not in Claude's Linux-aarch64 project shell).
If `uv run tda-panel` reports `No module named tda_panel`, use `cd src && uv run python -m tda_panel.cli <command>`.
```bash
uv run python scripts/inventory_atlasplus.py --atlas-dir Data/raw --out docs/DATA_DICTIONARY.md
uv run python scripts/build_ehe_reference.py          # Data/reference/ehe_phase1.csv
uv run python scripts/build_suppression_profile.py --raw Data/raw/atlas_all.parquet
uv run tda-panel build-panel      # Data/interim/panel_county_year.parquet
uv run tda-panel build-geo        # Data/derived/geo/*            (~2 min the first time)
uv run tda-panel smooth           # Data/derived/smoothed/*       (~1.5 min)
uv run tda-panel persist      # ★ # Data/derived/diagrams/*       (~15 s)
uv run tda-panel spike        # ★ # reports/spike_prominence_ehe.md and maps
uv run tda-panel basins           # Data/derived/basins/*
uv run tda-panel pairs            # Data/derived/pairs/*          (fixed pairs and the pair panel)
uv run tda-panel vineyards        # Data/derived/{merge_trees,vineyards}/*  (~30 s; checks union-find against GUDHI's diagrams)
uv run tda-panel distances    # ★ # Data/derived/distances/*      (~1.5 min)
Rscript r/event_study_fixed_pairs.R   # Data/derived/event_study/event_study_{coefs,tests}_*  (arrow, dplyr, fixest)
uv run tda-panel wildboot         # wild cluster bootstrap p-values (~15 min); checks its regression against fixest first
uv run tda-panel bootstrap --processes 2   # ★ for the distance column; ~20 min; resumes if interrupted
uv run pytest -q
```
BYM2 (optional, robustness only): `stan/bym2_censored.stan` via cmdstanpy, then `uv run tda-panel bym2-assemble`.

## Where things are
| Path | What |
|---|---|
| `CLAUDE.md` | Standing instructions and conventions for Claude sessions. Start here in a new session. |
| `docs/PROGRESS.md` | Phase checklist, where we left off, the single next action. |
| `docs/DECISIONS.md` | Every decision and its reason, dated. |
| `docs/METHODS.md` | Derivations: the complex, prominence, invariance, EB smoothing, the event study and its inference, distances. |
| `docs/R_PYTHON_ROSETTA.md` | Every Python idiom used here with its R equivalent. |
| `docs/BUILD_PROMPT.md` | The original specification. |
| `Guides/01_CONTINUANCE_MANUAL.md` | How to add the next state. Updated after every session. |
| `Guides/02_ECONOMISTS_GUIDE_TO_TDA.md` | Terms, definitions and interpretation for an economist. |
| `Guides/03_MEMO_TO_ADAMS.md` | What the tool is and what it found, with two California examples. |
| `Guides/04_TOPOLOGY_BASICS_FOR_SETH.md` | A study map of the mathematics, with exercises tied to the code. |
| `Guides/05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md` | The proposed paper: vineyards, basins, noise floor, and the null on prominence. |
| `reports/` | Generated reports: spike, noise, basins, vineyards, distances, adjacency validation. |
| `src/tda_panel/` | The pipeline (`cli.py` lists the commands). `app/` the Shiny app. `r/` R scripts. `tests/` pytest. |

## Ground rules
Raw data in `Data/raw/` is read-only. `Data/raw`, `Data/interim` and `Data/derived` are never committed. No Streamlit,
no giotto-tda. Signs are flipped only in `src/tda_panel/filtrations.py`: stored classes are superlevel, birth ≥ death.
