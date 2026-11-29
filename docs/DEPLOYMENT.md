# Deployment: GitHub → Posit Connect Cloud, data in Cloudflare R2 (G-3)

How Shiny-TDA runs publicly, where its data lives, and how a data release is made. Decision log entry: `docs/DECISIONS.md`
G-3 (2026-11-29). The same architecture serves Shiny-HIV-Econometrics (`stif`); the two apps share the bucket and the
data-layer interface, not code (each repository has its own identical copy of `data_access.py`).

## Architecture

| Piece | What | Where |
|---|---|---|
| Source code | this repository (primary, pushed from `~/Workshop/Shiny Projects/Shiny-TDA`) | https://github.com/seth-meyer/Shiny-TDA |
| App hosting | Posit Connect Cloud (account `seth-meyer`, Free), deployed with rsconnect-python: `scripts/deploy_connect_cloud.sh` | https://01a2296d-9a8e-4945-0db3-c7cd10cc256e.share.connect.posit.cloud/ (content `01a2296d-9a8e-4945-0db3-c7cd10cc256e`) |
| Data | immutable release `shiny-tda/v1.0.0` in R2 bucket `research-data` (public, read-only) | dev URL `https://pub-d10927e51f394326bd9e45b781816306.r2.dev/shiny-tda/v1.0.0/` |
| Data layer | `app/data_access.py`: local `Data/` (default) or the remote release through DuckDB `httpfs` | `app/state.py` (`Store.data`) |
| Website | project page `projects/shiny-tda.qmd` | https://seth-meyer.github.io/projects/shiny-tda.html |

Code and data never travel together: the deployment bundle is the git repository (no `Data/derived`), and the app reads
the release over HTTPS. A data update is a new release name plus a one-line change of `state.DATA_RELEASE`; a code
update never touches the data.

## Data modes (environment variables)

| Variable | Local development | Posit Connect Cloud |
|---|---|---|
| `DATA_MODE` | unset (= `local`): reads `Data/` exactly as before | `remote` |
| `DATA_BASE_URL` | — | the public data origin, e.g. `https://pub-d10927e51f394326bd9e45b781816306.r2.dev` (development only; see "Open items") |
| `DATA_RELEASE` | — | unset: the release this app version pins (`v1.0.0`) |
| `DATA_DIR` | optional: another folder with the `Data/` layout | — |
| `DUCKDB_EXTENSION_DIRECTORY` | — | optional, if the home directory is read-only (otherwise `~/.duckdb`, then a temp folder) |

No credential exists anywhere in the app: the release is public. Uploads use the publisher's own `cf auth login` (Seth's
Mac); they never use an app setting.

Remote mode: one DuckDB connection per Shiny session (opened on its first read, closed when the session ends; reads at
app start-up use one process connection), `httpfs` loaded once per connection, every query on its own cursor. A Parquet
read fetches the footer and only the column chunks it needs (HTTP range requests); the release manifest is the file
index, so `exists()`/`glob()` never list the bucket. Results equal `pandas.read_parquet` on the local copy exactly: DuckDB's
Arrow output is cast back to the file's stored Arrow schema (all-null columns, int16 years), and the 150 `priors_*` files,
whose columns `A_ml` and `a_ml` differ only in case (DuckDB matches names case-insensitively), are read positionally.
Every table is memoised by `Store`, as before, so each file is fetched at most once per process.

## Posit Connect Cloud settings

**Live since 2026-11-29 (G-5):** https://01a2296d-9a8e-4945-0db3-c7cd10cc256e.share.connect.posit.cloud/, public. Deployed from the command line with rsconnect-python (not
through the GitHub integration, so pushing to `main` does **not** redeploy). To redeploy after a code change:

```bash
scripts/deploy_connect_cloud.sh
```

It runs `rsconnect deploy shiny .` with the entry point, the variables below and the exclusions (no data, reports,
tests or build outputs go up; the bundle is about 1-2 MB), and updates the same content through the record in
`rsconnect-python/` (git-ignored). One-time setup on a new machine: `uv tool install rsconnect-python`, then
`rsconnect add --connect-cloud --account seth-meyer --name connect-cloud` (browser sign-in; the credential is kept
by rsconnect, never in the repository). Python 3.12 comes from `.python-version`.

Hosted checks (2026-11-29): the page returns 200; the sidebar reads `Shiny-TDA 0.0.1 · data release shiny-tda v1.0.0`; the Map ↔ Diagram tab renders its map and diagram;
two sessions at once each connect with no output errors; a republish keeps the same URL. The app URL sends no
`X-Frame-Options` or CSP `frame-ancestors` header, so it can be embedded (the Connect Cloud wrapper page cannot).

The same settings, if you ever switch to the GitHub integration instead (Publish → Shiny in the web UI):

1. Publish → Shiny → repository `seth-meyer/Shiny-TDA`, branch `main`, **primary file `shiny-tda-app.py`** (the app itself, at the root;
   a hyphenated module name imports fine).
2. **Python 3.12** (the project requires `>=3.12,<3.13`; the dropdown's default is 3.11).
3. Dependencies: `requirements.txt` at the root, exported from the `app` dependency group only (no GUDHI, POT, geopandas
   or R): `uv export --only-group app --no-hashes --no-emit-project --format requirements-txt -o requirements.txt`.
   Re-export it whenever `uv.lock` changes.
4. Variables: `DATA_MODE=remote`, `DATA_BASE_URL=<public data origin>`.
5. "Automatically publish on push" is on by default: every push to `main` redeploys. Turn it off in the content settings
   if you want to publish by hand.
6. After the first deploy, check: the sidebar footer reads `data release shiny-tda v1.0.0`; the Map, Basins and Event Study
   tabs load; two browsers at once work independently.
7. Resources (content settings): Connect Cloud starts up to 10 worker processes per app by default (20 connections
   each), and every worker loads and memoises its own copy of the data: about 350 MB per worker as measured here.
   On a plan with little memory, lower **Max Worker Processes** (1-2 is plenty for light traffic) rather than
   letting workers run out of memory. The default Startup Timeout (60 s) is ample: start-up takes about 2 s.
   A custom name gives `https://[account-name]-[custom-name].share.connect.posit.cloud`.

## Making a data release

```bash
uv run python scripts/data_release.py build   --release v1.1.0     # manifest -> dist/data-release/shiny-tda/v1.1.0/
uv run python scripts/data_release.py publish --release v1.1.0     # needs `cf auth login`; manifest uploaded last
uv run python scripts/data_release.py verify  --release v1.1.0 --base-url https://<public data origin>
```

Then set `DATA_RELEASE = "v1.1.0"` in `app/state.py`, run the tests, commit and push. Rules: a release name is never
reused; `publish` refuses to overwrite an object with different content and stops if the release's manifest already
exists; `verify` must report 0 failures before the app pins the release. What goes in a release is `data_release.json`
(include/exclude globs, groups, sources, licence). `Data/derived/smoothed/_*` (BYM2 working files) is left out.

The manifest (`<release>/manifest.json`, copy at `manifests/shiny-tda-<release>.json`) records for every file its bytes,
SHA-256, MD5, group, and for Parquet the rows, row groups, compression, writer and Arrow schema; plus the sources, access
dates, licence (derived data CC BY 4.0, L-1), producing commit and creation time.

## Audit (2026-11-29)

- **App data reads:** all in `app/state.py` (`Store`): per geography `Data/derived/geo/<geo>/{vertices,edges}.parquet` and
  `display.geojson`; `smoothed/smoothed_<method>_w<w>_<geo>` and `priors_w<w>_<geo>`; `diagrams`, `basins`, `vineyards`,
  `merge_trees`, `distances`, `event_study`, `bootstrap`; `Data/reference/ehe_phase1.csv`. The app never reads
  `Data/raw`, `Data/interim`, `derived/pairs` or `summary.json`.
- **Inventory (release v1.0.0):** 2,115 files, 208.6 MB, 4,261,635 rows. Groups: geo 203 files / 6.9 MB; smoothed 454 /
  135.7 MB; diagrams 300 / 18.1 MB; merge_trees 300 / 4.3 MB; vineyards 300 / 16.0 MB; basins 200 / 6.5 MB; distances 350
  / 5.3 MB; event_study 3; bootstrap 4 / 15.8 MB; reference 1. Largest app file: `smoothed_eb_local_w2_national_conus`
  (9.5 MB, 105,706 rows).
- **Layout:** every file is Snappy-compressed with one row group (only `boot_draws`, which the app never reads, has two),
  written by pyarrow 26.0.1 (event study: R arrow). Files are small and the app reads each whole (memoised), so
  row-group pruning would not help; no repartitioning. Within each family the column names agree; types differ in two
  writer artefacts (all-null string columns stored as Null type; `year` int16 vs int64), handled in the data layer.
- **Shared data:** no file is shared with stif byte for byte. Both use AtlasPlus HIV data, Census geography and the EHE
  list, built separately; consolidating them would change results and is not proposed.
- **Licensing:** derived tables CC BY 4.0 (L-1); raw inputs from federal sources, credited in `Data/reference/SOURCES.md`.
  County aggregates only; suppression is carried as `obs_status`. Public hosting is permitted.
- **Verification:** `data_release.py verify`: 2,115/2,115 files identical to local reads (`assert_frame_equal`,
  `check_exact=True`), `exists`/`glob` agree in all 60 folders. Test suite: 432 pass locally (the original count); the 37
  app tests pass with `DATA_MODE=remote` against R2; `tests/test_data_access.py` (session connections, settings,
  conversions) passes.
- **Performance (Seth's Mac → r2.dev, first load, uncached):** start-up 1.4–1.7 s (local 0.03 s); national view with the
  sidebar options and the default surface 3.6–4.1 s (local 0.3 s); California view 0.7–0.9 s; any memoised view 0 s.
  Peak memory 350 MB (local 260 MB: DuckDB). Remote is slower, as expected; nothing is optimised yet. Candidates if
  needed after measuring on Connect Cloud: a compact manifest (3.5 MB of indented JSON), and reading the 8 options files
  concurrently.

## Status against the implementation brief

| Item | Status |
|---|---|
| Bucket `research-data`, immutable versioned paths, manifest with SHA-256/schema/rows/sources/licence | done |
| Representative file first, HTTP range requests (206, `Accept-Ranges: bytes`), DuckDB partial reads | done (count(\*) read 16 KB of 8.5 MB; one column 1.06 MB) |
| Data layer: local default, remote via DuckDB, one connection per session, closed at session end | done |
| Remote results equal local results | done (every file; app tests in remote mode) |
| Release identifier shown in the app | done (sidebar footer) |
| `requirements.txt`, entry point, Python version | done (`shiny-tda-app.py`, 3.12) |
| Custom data domain; r2.dev for development only | **open**: the Cloudflare account has no domain (zone) yet |
| Cache headers for immutable releases | **open**: set with a Cache Rule on the custom domain (`cf` uploads cannot set `Cache-Control`; r2.dev is not CDN-cached) |
| Deploy and test on Connect Cloud (start-up, data, two sessions, republish, iframe headers) | done 2026-11-29: https://01a2296d-9a8e-4945-0db3-c7cd10cc256e.share.connect.posit.cloud/ |
| Website: app link, embed | project page live (versions, data release, sources, citation) and linked from Research; the app link and embed are commented until the app URL exists |

## Open items

1. **Custom domain** (e.g. `data.<your-domain>`): add a domain to Cloudflare, attach it to `research-data`
   (`cf r2 buckets domains custom create research-data ...`), add a Cache Rule for `/*/v*/*` (Edge and Browser TTL one
   year: the paths are immutable), then set `DATA_BASE_URL` to it on Connect Cloud and disable r2.dev. r2.dev is
   rate-limited and meant for development.
2. **Measure on Connect Cloud** (deployed 2026-11-29): start-up and first-view latency and memory there, from the
   content's metrics in the Connect Cloud UI (the numbers above are from a home connection).
3. **Embedding:** allowed (no framing headers on the app URL). The website links the app instead, on purpose: an
   embed starts an app session on every page view. The iframe snippet is ready, commented, in `projects/shiny-tda.qmd`.
