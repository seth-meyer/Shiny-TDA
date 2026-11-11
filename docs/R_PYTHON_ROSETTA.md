# R ↔ Python Rosetta

Seeded from the build prompt (Appendix B); extended as the code base grows.

| Task | R | Python |
|---|---|---|
| Read parquet | `arrow::read_parquet()` | `pd.read_parquet()` |
| Group + summarise | `dplyr::group_by() \|> summarise()` | `df.groupby().agg()` |
| Spatial data | `sf::st_read()`, `st_touches()` | `geopandas.read_file()`, `.touches()` / `shapely` |
| Spatial weights | `spdep::poly2nb(queen = TRUE)` | `libpysal.weights.Queen` (or shapely STRtree) |
| Persistence | `TDA::filtrationDiag()` | `gudhi.SimplexTree().persistence()` |
| Diagram distances | `TDA::bottleneck()`, `TDA::wasserstein()` | `gudhi.bottleneck_distance()`, `gudhi.wasserstein.wasserstein_distance()` |
| Reactive value | `reactive()` | `@reactive.calc` |
| Side effect on input | `observe()` / `observeEvent()` | `@reactive.effect` (+ `@reactive.event`) |
| Input access | `input$year` | `input.year()` |
| Render plot | `renderPlotly()` | `@render_plotly` (shinywidgets) |
| Event study | `fixest::feols(y ~ i(t, D, ref = -1) \| id + year)` | (stay in R; Python exports `pair_panel.parquet`) |

## Added in Phase 0 (used in `scripts/inventory_atlasplus.py`)

| Task | R | Python |
|---|---|---|
| Count values of a column | `dplyr::count(df, col)` | `df[col].value_counts()` |
| Two-way table | `table(df$a, df$b)` / `janitor::tabyl()` | `pd.crosstab(df.a, df.b)` |
| Number of distinct values | `dplyr::n_distinct(x)` | `s.nunique()` |
| Missing indicator | `is.na(x)` | `s.isna()` |
| Regex match on strings | `stringr::str_detect(x, "^\\d{5}$")` | `s.str.fullmatch(r"\d{5}")` |
| Long → wide | `tidyr::pivot_wider()` | `df.pivot_table(index=, columns=, values=)` |
| Add a column in a pipe | `dplyr::mutate(p = cases / rate)` | `df.assign(p=lambda d: d.cases / d.rate)` |
| Markdown table | `knitr::kable(df)` | `df.to_markdown()` |
| Nullable integer | `integer` with `NA_integer_` | pandas `Int64` (capital I); plain `int64` cannot hold NA |
| Project env / lockfile | `renv::restore()` from `renv.lock` | `uv sync` from `uv.lock` |
| CLI args | `optparse` / `commandArgs()` | `argparse` (scripts), `typer` (the `tda-panel` CLI) |
