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

## Added in Phase 1

| Task | R | Python |
|---|---|---|
| Read a shapefile from a zip | `sf::st_read("/vsizip/x.zip")` | `geopandas.read_file("zip://x.zip")` |
| Attributes only, no geometry | `sf::st_drop_geometry()` | `read_file(..., ignore_geometry=True)` |
| Which polygons intersect | `sf::st_intersects(x, x)` | `shapely.STRtree(geoms).query(geoms, predicate="intersects")` |
| Shared boundary of two polygons | `sf::st_intersection(a, b)` | `shapely.intersection(a, b)` (vectorized over arrays) |
| Dissolve by group | `dplyr::group_by() \|> summarise()` on an sf object | `gdf.dissolve(by=...)` |
| Reproject | `sf::st_transform(x, 5070)` | `gdf.to_crs(5070)` |
| Lag within group | `dplyr::lag()` after `group_by()` | `df.groupby(keys).col.shift(1)` |
| Checked join | `dplyr::left_join(relationship = "one-to-one")` | `df.merge(..., validate="1:1")` |
| Config file | `yaml::read_yaml()` | `yaml.safe_load()` |
| CLI with subcommands | `Rscript` + `optparse` | `typer` (`tda-panel build-panel`) |
| Assert in a pipeline | `stopifnot()` | `assert` / `raise ValueError` |

## Added in Phase 2

| Task | R | Python |
|---|---|---|
| log Gamma function | `lgamma(x)` | `scipy.special.gammaln(x)` |
| log-sum-exp | `matrixStats::logSumExp(x)` | `scipy.special.logsumexp(x, axis=1)` |
| Box-constrained optimisation | `optim(par, fn, method = "L-BFGS-B", lower, upper)` | `scipy.optimize.minimize(fn, x0, method="L-BFGS-B", bounds=...)` |
| Negative binomial pmf | `dnbinom(k, size = a, prob = b/(b+n))` | `scipy.stats.nbinom.pmf(k, a, b/(b+n))` |
| Numerical integration | `integrate(f, 0, Inf)` | `scipy.integrate.quad(f, 0, np.inf)` |
| Global EB (uncensored, moments) | `spdep::EBest(n = y, x = pop)` | `smoothing.smooth_global(units, prior="marshall")` |
| Local EB | `spdep::EBlocal(y, pop, nb)` | `smoothing.smooth_local(units, neighbours)` |
| Vectorised if/else | `dplyr::if_else()` / `case_when()` | `np.where()` / `np.select()` |
| A record type | `list(...)` / S3 class | `@dataclass` |
| Seeded RNG | `set.seed(1); rgamma(); rpois()` | `rng = np.random.default_rng(1); rng.gamma(); rng.poisson()` |

## Added in Phase 3

| Task | R | Python |
|---|---|---|
| Persistence with generator locations | `TDA::filtrationDiag(filt, maxdimension = 1, library = "Dionysus", location = TRUE)` | `st = gudhi.SimplexTree(); ...; st.compute_persistence(); st.persistence_pairs()` |
| Insert a simplex with a value | (build the filtration list by hand) | `st.insert([i, j], filtration=value)` |
| Bottleneck distance | `TDA::bottleneck(D1, D2)` | `gudhi.bottleneck_distance(D1, D2)` |
| Rank with a tie-break key | `order(-f, seq_along(f))` | `np.lexsort((np.arange(n), -f))` (last key is primary) |
| Delaunay triangulation | `geometry::delaunayn(pts)` | `scipy.spatial.Delaunay(pts).simplices` |
| Property-based tests | `hedgehog` / `quickcheck` | `hypothesis` (`@given(...)`) |
| Skip a test if a package is missing | `testthat::skip_if_not_installed("pkg")` | `pytest.importorskip("pkg")` |
| Expect an error | `testthat::expect_error()` | `with pytest.raises(ValueError):` |

## Added in Phase 6 (Shiny app)

| Task | R | Python |
|---|---|---|
| Shiny module | `fooUI <- function(id) { ns <- NS(id); ... }` + `fooServer <- function(id) moduleServer(id, function(input, output, session) {...})` | `@module.ui def panel_ui(): ...` + `@module.server def panel_server(input, output, session, ctx): ...`; call `panel_ui("md")`, `panel_server("md", ctx=ctx)` |
| Shared selection | `sel <- reactiveVal(NULL); sel("H0:06075"); sel()` | `sel = reactive.value(None); sel.set("H0:06075"); sel()` |
| Derived reactive | `x <- reactive({ ... })` | `@reactive.calc def x(): ...` |
| Side effect | `observe({ ... })` / `observeEvent(input$go, { ... })` | `@reactive.effect def _(): ...` / add `@reactive.event(input.go)` |
| Read without depending | `isolate(input$x)` | `with reactive.isolate(): input.x()` |
| Stop quietly | `req(x)` | `req(x)` |
| Update an input | `updateSelectInput(session, "window", choices = ch, selected = s)` | `ui.update_select("window", choices=ch, selected=s)` |
| Plotly output | `plotlyOutput("map")` + `renderPlotly({ p })` | `output_widget("map")` + `@render_widget def map(): return go.FigureWidget(fig)` |
| Change a drawn plot in place | `plotlyProxy("map", session) |> plotlyProxyInvoke("restyle", list(z = list(z)), list(0))` | `w = map.widget; with w.batch_update(): w.data[0].update(z=z)` |
| Plot click | `event_data("plotly_click", source = "map")$pointNumber + 1` | `w.data[0].on_click(lambda trace, points, state: points.point_inds[0])` (0-based) |
| Data table with row selection | `DT::datatable(df, selection = "single")`; `input$tbl_rows_selected` | `render.DataGrid(df, selection_mode="row")`; `tbl.cell_selection()["rows"]` (0-based) |
| Tile-free choropleth | `plot_ly(type = "choroplethmap", geojson = gj, locations = fips, z = z) |> layout(map = list(style = "white-bg"))` | `go.Choroplethmap(geojson=gj, locations=fips, z=z, featureidkey="properties.fips")`, `layout.map.style = "white-bg"` |
| Dissolve polygons to an outline | `sf::st_union(x) |> sf::st_boundary()` | `shapely.ops.unary_union(polys).exterior` |
| Memoised reader | `memoise::memoise(function(geo, w) arrow::read_parquet(...))` | a dict cache keyed by the arguments (`Store._memo`) |
| Run the app | `shiny::runApp("app")` | `uv run shiny run shiny-tda-app.py` (add `--reload` while editing) |

## Added in Phase 5b (union-find, vineyards)

| Task | R | Python |
|---|---|---|
| Union-find `find` with path compression | `find <- function(v) { r <- v; while (parent[r] != r) r <- parent[r]; parent[v] <<- r; r }` | a `while` loop over a NumPy `parent` array (`prominence.superlevel_h0`) |
| Optimal assignment | `clue::solve_LSAP(C)` | `scipy.optimize.linear_sum_assignment(C)` |
| Breadth-first search to depth k | `igraph::ego(g, order = k, nodes = v)` | `collections.deque` loop (`vineyards.hops_from`) |
| Group, then iterate in order | `for (g in split(d, d$year))` | `for year, g in d.groupby("year", sort=True):` |
| Previous-row comparison within group | `dplyr::lag(col_fips) != col_fips` | done explicitly by joining year t to year t-1 (`vineyards.step`) |
| Command-line argument | `commandArgs(trailingOnly = TRUE)` | `typer.Option(...)` / `sys.argv` |
| Write parquet for the other language | `arrow::write_parquet(df, path)` | `df.to_parquet(path, index=False)` |
| Joint Wald test on a coefficient subset | `fixest::wald(m, keep = "^event_time::-")` | `statsmodels` `res.wald_test(R)` |

## Added in Phase 5c (inference)

| Task | R | Python |
|---|---|---|
| Two-way FE event study | `fixest::feols(y ~ i(event_time, treat, ref = -1) \| pair_id + year, cluster = ~state)` | `inference.fit(d, "y")` (within transformation + OLS + CR1) |
| Within transformation | `fixest::demean(y, f)` | subtract row means and column means of a (pair, year) array, add the grand mean |
| Wild cluster bootstrap | `fwildclusterboot::boottest(m, param, clustid, B, impose_null = TRUE)` | `inference.wild_test(m, idx, B, seed)` |
| Rademacher weights | `sample(c(-1, 1), G, replace = TRUE)` | `rng.choice([-1.0, 1.0], size=G)` |
| Poisson draws | `rpois(n, lambda)` | `rng.poisson(lam)` |
| Independent seeded streams | `parallel::clusterSetRNGStream()` / L'Ecuyer | `np.random.SeedSequence(seed).spawn(B)` |
| Parallel map | `parallel::mclapply(jobs, f, mc.cores = 2)` | `multiprocessing.Pool(2).imap_unordered(f, jobs)` |
| Tensor contraction | nested `crossprod()` / `apply()` | `np.einsum("ptk,ptb->bk", X, Y)` |
| Save / resume intermediate results | `saveRDS()` per replicate | `np.savez_compressed()` per replicate |

## Added at the close of Phases 5-7

| Task | R | Python |
|---|---|---|
| Bottleneck distance | `TDA::bottleneck(D1, D2, dimension = 0)` | `gudhi.bottleneck_distance(A, B)` (points must have x <= y: swap our columns) |
| Wasserstein distance | `TDA::wasserstein(D1, D2, p = 2, dimension = 0)` | `gudhi.wasserstein.wasserstein_distance(A, B, order=2, internal_p=np.inf)` |
| Long table to symmetric matrix | `xtabs(value ~ a + b)` then `m + t(m)` | `d.pivot(index="a", columns="b", values="value")` then `m.combine_first(m.T)` |
| Heat map | `ggplot(d, aes(b, a, fill = value)) + geom_tile()` | `go.Heatmap(z=m.to_numpy(), x=m.columns, y=m.index)` |
| Depth-first walk of a tree | recursion over `split(child, parent)` | an explicit stack: `while stack: p = stack.pop(); stack += children[p]` |
| Regex with a replacement function | `stringr::str_replace_all(x, pattern, function(m) ...)` | `re.compile(pattern).sub(lambda m: ..., x)` |
| Render markdown in Shiny | `shiny::includeMarkdown()` + `withMathJax()` | `ui.markdown(text)`; formulas protected first (`modules/methods.py`) |
| Keep None out of NaN | lists keep `NULL`; data-frame columns coerce to `NA` | keep keys in a Python list or an `object` Series; a float column turns `None` into `NaN` |
| Run JavaScript on every plotly map of the page | `htmlwidgets::onRender(p, "function(el) { ... }")` on each widget | one page script, `ui.head_content(ui.tags.script(js))`, that finds each `.js-plotly-plot` with a `MutationObserver` (`app/map_limits.py`) |
| Limit a map's zoom and panning | the same MapLibre calls inside `onRender` | `map.setMinZoom(z)`, `map.setMaxZoom(z + Math.log2(3))`, `map.setMaxBounds(box)` on `gd._fullLayout.map._subplot.map` |
| Read local or remote data with one switch | `if (Sys.getenv("DATA_MODE") == "remote") DBI::dbGetQuery(con, "SELECT * FROM read_parquet(?)", params = list(url)) else arrow::read_parquet(path)` | `Store.data.read_parquet(path)` (`app/data_access.py`; `DATA_MODE=remote` reads the R2 release through DuckDB) |
| One database connection per Shiny session | `con <- duckdb::dbConnect(duckdb::duckdb()); session$onSessionEnded(function() DBI::dbDisconnect(con))` | `data_access.DataStore._connection()`: opened on the session's first read, `session.on_ended(...)` closes it |
