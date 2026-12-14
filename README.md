# Shiny-TDA: the topology of county HIV diagnosis rates, 2008–2024

**Live app:** https://01a2296d-9a8e-4945-0db3-c7cd10cc256e.share.connect.posit.cloud/ · project page and citation: https://seth-meyer.github.io/projects/shiny-tda.html

Shiny-TDA describes the spatial structure of HIV diagnosis rates across U.S. counties, year by year, using persistent homology,
and serves the results in an interactive Shiny for Python application. It was built for dissertation research on the
federal *Ending the HIV Epidemic* (EHE) initiative by Seth Meyer, Department of Economics, University of Wisconsin–Milwaukee.

Treat the smoothed log diagnosis rate as terrain over the county map. Peaks are local maxima of the rate; each peak's
**prominence** is how far its rate stands above the saddle (the *col*) that separates it from a higher peak. The project
follows these peaks through time (vineyards), assigns every county to the peak it drains to (basins), records which peak is
absorbed into which (merge trees), and measures how much of all this is count noise (a parametric-bootstrap noise floor).

## What it found

- **Descriptively, the structure is informative.** Prominence ranks places by how much they stand out from their
  surroundings rather than by level, and basins show which designated counties are peaks and which sit on the slopes of
  another county's peak, sometimes across state lines.
- **Causally, it is uninformative about EHE.** A fixed-pair event study of prominence (453 peak–col pairs defined on
  2012–2014; 29 treated, in 18 states) finds no detectable post-2020 change (wild cluster bootstrap p = 0.59). The reason is measurable:
  the col is usually a small county with suppressed or zero counts, and about two thirds of a prominence coefficient's
  sampling variance is count noise at the col.
- **There is a high noise floor.** Redrawing the counts moves a year's national diagram by a median 0.46 log points, more than
  the typical prominence (≈ 0.4) and the typical year-to-year change (0.39).

Details: [`Guides/05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md`](Guides/05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md) and
[`docs/METHODS.md`](docs/METHODS.md) §6. Every decision and its reason is logged in [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Coverage

| Geography | What it is |
|---|---|
| `national_conus` | The lower 48 states and DC: 3,109 vertices (counties, with Connecticut's nine planning regions). |
| `state:XX` | Each of the 48 contiguous states and DC, with a ring of out-of-state neighbours as a buffer so border counties are not edges of the map. |

Alaska and Hawaii are left out by design (not EHE jurisdictions; no shared topology with the contiguous U.S.).
Indicators: HIV diagnoses (primary) and HIV prevalence, ages 13 and over. Smoothing: empirical Bayes with a national
(global) or neighbourhood (local) prior; 1-, 2- and 3-year pooling windows.

## Data

All inputs are public. Four pieces, in three places:

| What | Where | Size |
|---|---|---|
| County counts from CDC AtlasPlus (NCHHSTP), HIV diagnoses and prevalence, 2008–2024 | in the repository: `Data/raw/atlas_all.parquet` (Alabama's HIV rows appended; the file before that edit is in `Data/raw/backup/`) | 1 MB |
| Reference tables: EHE Phase I list, FIPS crosswalk, Census population files | in the repository: `Data/reference/` | < 1 MB |
| Census TIGER/Line and cartographic-boundary county shapefiles, Census county adjacency file | `tda-ehe-reference-v1.zip`, **not published yet**: the `data-v1` GitHub release was never created (G-3) | 169 MB |
| Every derived table the app reads: geographies, surfaces, diagrams, merge trees, vineyards, basins, distances, event study, bootstraps | data release **`shiny-tda` v1.0.0** in Cloudflare R2, with a manifest of checksums, schemas and row counts (`docs/DEPLOYMENT.md`) | 209 MB |

`scripts/data_release.py fetch` restores `Data/derived/` from the data release (each file's SHA-256 is checked); with
it in place the app runs without rebuilding anything, offline. The app can also read the release directly, with no
download, by setting `DATA_MODE=remote` (how the hosted app runs; `docs/DEPLOYMENT.md`). Sources and access dates for every reference file are
in [`Data/reference/SOURCES.md`](Data/reference/SOURCES.md); `docs/DATA_DICTIONARY.md` documents the raw columns.
CDC suppresses counts of 1 to 4; the pipeline treats them as interval-censored, never as zero.

`Data/interim/` is not published: `uv run tda-panel build-panel` recreates it in about a minute.

## Setup

Requires [uv](https://docs.astral.sh/uv/) (Python 3.12) and, for the event study, R with `arrow`, `dplyr` and `fixest`.

```bash
git clone https://github.com/seth-meyer/Shiny-TDA.git
cd Shiny-TDA
uv sync                       # builds .venv from uv.lock, including GUDHI
uv run python scripts/data_release.py fetch --release v1.0.0 --base-url https://<public data origin>   # Data/derived
uv run pytest -q
```

## Run the app

```bash
uv run shiny run shiny-tda-app.py   # then open the address it prints (http://127.0.0.1:8000)
```

The app reads `Data/derived/` only. Pick a geography in the sidebar; the tabs are **Map ↔ Diagram** (click a peak on either
side to see its peak and col), **Basins**, **Data & Noise** (published, zero, suppressed, by year), **Vineyard**,
**Distances**, **Event Study** (national), **Merge Tree** and **Methods**.

## Rebuild the pipeline

Run from the project root, in this order. Most commands take `--geo national_conus` or `--geo state:XX` to rebuild one
geography; without it they loop over every geography in `config/project.yaml`. If `uv run tda-panel` reports
`No module named tda_panel`, use `cd src && uv run python -m tda_panel.cli <command>`.

```bash
uv run python scripts/inventory_atlasplus.py --atlas-dir Data/raw --out docs/DATA_DICTIONARY.md
uv run python scripts/build_ehe_reference.py            # Data/reference/ehe_phase1.csv
uv run python scripts/build_suppression_profile.py --raw Data/raw/atlas_all.parquet
uv run tda-panel build-panel        # Data/interim/panel_county_year.parquet
uv run tda-panel build-geo          # nerve of the county polygons (US cached once, then cut per geography)
uv run tda-panel smooth             # empirical-Bayes surfaces, noise report
uv run tda-panel persist            # persistence diagrams, H0 and H1 (GUDHI)
uv run tda-panel basins             # watershed basins for four periods
uv run tda-panel pairs              # fixed peak–col pairs and the pair panel
uv run tda-panel vineyards          # merge trees (union-find, checked against GUDHI) and vineyards
uv run tda-panel distances          # year × year diagram distances; robustness to the complex
Rscript r/event_study_fixed_pairs.R # event study → Data/derived/event_study/
uv run tda-panel wildboot           # wild cluster bootstrap p-values (~15 min)
uv run tda-panel bootstrap --processes 2   # parametric bootstrap, B = 200 (~20 min; resumes if interrupted)
```

Optional: `uv run tda-panel spike` writes the Phase 4 spike report; BYM2 surfaces come from `stan/bym2_censored.stan` via
cmdstanpy and `uv run tda-panel bym2-assemble` (robustness only).

## Repository layout

| Path | Contents |
|---|---|
| `src/tda_panel/` | The pipeline. `cli.py` lists every command. |
| `shiny-tda-app.py`, `app/` | The Shiny for Python app: the entry point at the root; `app/` holds `state.py`, `plots.py`, `data_access.py` and one module per tab. |
| `r/` | R scripts: the event study and BYM2 smoothing. |
| `tests/` | pytest suite: topology (shift invariance, stability, union-find against GUDHI), data, smoothing, app. |
| `config/project.yaml` | Geographies, years, smoothing, suppression interval, display rules. |
| `docs/METHODS.md` | Derivations: the complex, prominence, invariance, empirical Bayes, the event study and both bootstraps, distances. |
| `docs/DECISIONS.md` | Dated log of every design decision and its reason. |
| `docs/PROGRESS.md` | Phase checklist and current state. |
| `docs/R_PYTHON_ROSETTA.md` | Each Python idiom used here, with its R equivalent. |
| `docs/BUILD_PROMPT.md` | The original specification. |
| `reports/` | Generated reports: noise, basins, vineyards, distances, adjacency validation, spike report. |
| `Guides/` | Plain-language guides (below). |
| `CLAUDE.md` | Working instructions for AI-assisted sessions on this repository. |

**Guides**

| File | For |
|---|---|
| [`01_CONTINUANCE_MANUAL.md`](Guides/01_CONTINUANCE_MANUAL.md) | Extending the project: how a geography is added and checked. |
| [`02_ECONOMISTS_GUIDE_TO_TDA.md`](Guides/02_ECONOMISTS_GUIDE_TO_TDA.md) | Economists: a two-page digest, then definitions, the project's vocabulary and how to read the app. |
| [`03_MEMO_TO_ADAMS.md`](Guides/03_MEMO_TO_ADAMS.md) | A memo on what the tool is, what it adds, and two California examples. |
| [`04_TOPOLOGY_BASICS_FOR_SETH.md`](Guides/04_TOPOLOGY_BASICS_FOR_SETH.md) | A study map of the mathematics, with exercises tied to the code. |
| [`05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md`](Guides/05_PROPOSAL_DESCRIPTIVE_TOPOLOGY.md) | The proposed paper: vineyards, basins, the noise floor, and the null on prominence. |
| [`06_MEMO_HOW_BASINS_ARE_BUILT.md`](Guides/06_MEMO_HOW_BASINS_ARE_BUILT.md) | How the watershed basins are constructed, with figures. |

## Conventions

- **Superlevel storage.** Stored classes have birth ≥ death and persistence = birth − death ≥ 0. Signs are flipped in exactly
  one place, `src/tda_panel/filtrations.py`, and a test checks every stored class.
- **Vertices** are counties (county equivalents), indexed by FIPS in a stable order per geography.
- **2020 is its own regime**: flagged everywhere and dropped from the event study.
- **Diagnoses are not incidence.** Every rate here moves with testing and reporting as well as with transmission.

## Status and licence

Research code, v1 (November 2026). Results are working results, not peer reviewed.

- **Code** (`src/`, `app/`, `r/`, `scripts/`, `stan/`, `tests/`): MIT licence, in [`LICENSE`](LICENSE).
- **Derived data and documentation** (the `shiny-tda` data release tables, `docs/`, `Guides/`, `reports/`):
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Reuse freely with credit.
- **Raw inputs** (CDC AtlasPlus counts, Census files, the HHS EHE list) come from U.S. federal sources and are not
  relicensed here; sources and access dates are in [`Data/reference/SOURCES.md`](Data/reference/SOURCES.md).

Dependencies keep their own licences. GUDHI's code is MIT, but some of its modules depend on GPL libraries such as CGAL
([GUDHI licensing](https://gudhi.github.io/licensing)); check that before redistributing a bundle that includes it.

Created with Posit™ and Shiny®. Posit, RStudio, and Shiny are trademarks of Posit Software, PBC, all rights reserved, and may be registered in the United States Patent and Trademark Office and in other countries.
