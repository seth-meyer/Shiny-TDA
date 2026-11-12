# TDA-EHE — topological panel analysis of county HIV data

Status: **Phases 0–2 complete; Phase 3 (persistence) is next** (see `docs/PROGRESS.md`).

## Setup (macOS)
```bash
cd "~/Desktop/Workshop/Shiny Projects/TDA-EHE"
uv sync                      # R: renv::restore(); builds .venv from uv.lock (Python 3.12)
```

## What runs today (in this order)
```bash
uv run python scripts/inventory_atlasplus.py --atlas-dir Data/raw --out docs/DATA_DICTIONARY.md
uv run python scripts/build_ehe_reference.py          # Data/reference/ehe_phase1.csv
uv run python scripts/build_suppression_profile.py --raw Data/raw/atlas_all.parquet
uv run tda-panel build-panel                          # Data/interim/panel_county_year.parquet
uv run tda-panel build-geo                            # Data/derived/geo/*, reports/adjacency_validation.md (~2 min first time)
uv run tda-panel smooth                               # Data/derived/smoothed/*, reports/noise_report.md (~1.5 min)
uv run pytest -q
```
Persistence, the spike report and the app arrive in Phases 3–6.

## Where things are
- `docs/BUILD_PROMPT.md` — full specification. `CLAUDE.md` — condensed standing instructions.
- `docs/DATA_DICTIONARY.md` — generated inventory of `Data/atlas_all.parquet`.
- `docs/GATE0.md` — findings, proposed column mapping, open questions.
