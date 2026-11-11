# TDA-EHE — topological panel analysis of county HIV data

Status: **Phase 0 complete, waiting at Gate 0** (see `docs/GATE0.md`, `docs/PROGRESS.md`).

## Setup (macOS)
```bash
cd "~/Desktop/Workshop/Shiny Projects/TDA-EHE"
uv sync                      # R: renv::restore(); builds .venv from uv.lock (Python 3.12)
```

## What runs today
```bash
uv run python scripts/inventory_atlasplus.py --atlas-dir Data/raw --out docs/DATA_DICTIONARY.md
```
The CLI pipeline (`tda-panel build-panel | build-geo | smooth | persist | spike | ...`) and the app arrive in Phases 1–6.

## Where things are
- `docs/BUILD_PROMPT.md` — full specification. `CLAUDE.md` — condensed standing instructions.
- `docs/DATA_DICTIONARY.md` — generated inventory of `Data/atlas_all.parquet`.
- `docs/GATE0.md` — findings, proposed column mapping, open questions.
