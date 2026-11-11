# Gate 0 — inventory findings, proposed mapping, open questions

2026-11-11. Evidence for every number here is in `docs/DATA_DICTIONARY.md` (generated) or reproducible from
`Data/atlas_all.parquet`. Nothing has been written under `Data/`.

## 1. What the raw data is
One file, `Data/atlas_all.parquet`: 340,424 rows × 12 columns, long format, totals only (no sex/age/race strata), balanced rectangle.

| indicator (`disease`) | years | FIPS units | published rate denominator (in-file evidence) |
|---|---|---|---|
| `hiv_diagnoses`, `hiv_prevalence` | 2008–2024 | 3,163 + DC | ≈ 0.84 × the STI denominator ⇒ consistent with ages ≥ 13 |
| `chlamydia`, `gonorrhea`, `primary_and_secondary_syphilis` | 2000–2023 | 3,233 + DC | identical across the three ⇒ consistent with all ages |

- No duplicates on (fips, year, indicator). FIPS is a 5-character zero-padded string. No population column. `rate` is per 100k, 1 decimal.
- `year_note = "COVID-19 Pandemic"` is attached to every 2020 row and to nothing else.
- `cases_flag` has two values: "Data suppressed" and "Data not available". No sentinel numbers. `cases` NULL ⇔ flag present.

## 2. Findings that change the plan

**F1. HIV diagnoses are 35% suppressed and 41% zero.** Of 53,788 county-years: 19,050 suppressed, 21,900 published zeros,
156 not available, 12,682 (24%) with a published count ≥ 5. The smallest published non-zero HIV count is 5 (STI counts of 1–4 are
published). So in this file "suppressed" behaves as `1 ≤ y ≤ 4`, not as missing-at-random. Exception: Alaska publishes no zeros
at all (everything is suppressed), so there the flag can hide a zero. The 1–4 rule is an inference from the data; it still needs
checking against the AtlasPlus footnotes.

**F2. Alabama is absent from the HIV indicators** (all 67 counties; present for STIs). Alabama is one of the seven EHE rural
states and borders FL, GA, MS, TN. This looks like a missing export, not a release restriction, but only Seth can tell.

**F3. DC rows have lost their identifiers.** 106 rows carry `state = "unknown"` and NULL `fips`/`geo_level`/`geography`;
`source_file` is `AP * DC *.csv`. DC is an EHE jurisdiction. Fully published for HIV.

**F4. Connecticut is not broken for HIV in this file.** The 8 legacy counties are "Data not available" in every year; the 9
planning regions (09110–09190) carry a full 2008–2024 HIV series (back-cast by CDC), with published rates missing 2008–2019.
For STIs the legacy counties are published and the regions are not available. The 2020 TIGER vintage has the 8 counties, not the regions.

**F5. Alaska has zero usable county-level HIV counts** (96% suppressed, 4% not available). The optional `ak` geography is not
viable for HIV. Nebraska does have county data here. Hawaii: 45% suppressed.

**F6. FIPS vintage is already mostly 2020+.** 46102 (not 46113) and 51019 (no 51515) are used for all years; 02158 is used
(no 02270). Alaska carries old and new codes side by side with "not available" where a code did not exist
(02261 → 02063/02066 from 2020; 02280 → 02195/02275 and 02232 → 02105/02230 from 2019 in the STI series; 02201 never published).
The crosswalk therefore mostly reduces to retiring dead codes, and matters for STIs only.

**F7. Noise (estimate; population proxied by cases/rate from HIV prevalence, 13+).** With a national rate of ≈14 per 100k:

| geography | window | counties | `expected_count < 5` | median expected count |
|---|---|---|---|---|
| CONUS with data (no AL, CT) | 1 year (2022) | 3,032 | ≈1,940 (64%) | ≈3.1 |
| same | 3 years (2012–14) | 3,032 | ≈890 (29%) | ≈9.7 |
| same | 3 years (2022–24) | 3,032 | ≈920 (30%) | ≈9.4 |
| California | 1 year (2022) | 58 | 12 | ≈24 |
| California | 3 years | 58 | 3 | ≈70 |

The range from treating suppressed counts as 1 vs 4 moves the CONUS figures by about ±35 counties. Single-year national
diagrams are not defensible; 3-year pooling should be the national default.

**F8. Environment.** (a) macOS is case-insensitive, so `Data/` and `data/` are one directory. (b) Claude's shell cannot reach
census.gov or hiv.gov, and cannot see Seth's R installation.

## 3. Proposed column mapping → canonical panel (§4.2)

| canonical | source | rule |
|---|---|---|
| `fips` | `fips` | as is; DC rows (NULL fips, `source_file` matches `AP * DC *`) → `11001` |
| `state_fips` | `fips` | first two characters |
| `state_abbr` | `state` | as is; `unknown` → `DC` |
| `county_name` | `geography` | strip the trailing `, ST`; DC → "District of Columbia" |
| `year` | `year` | int64 → int16 |
| `indicator` | `disease` | already snake_case (`indicator` is only its display label) |
| `cases` | `cases` | float64 → nullable Int64 (all values are integers) |
| `suppressed` | `cases_flag` | `== "Data suppressed"` |
| `suppression_label` | `cases_flag` | raw label, NULL if published |
| `rate_published_per100k` | `rate` | as is |
| `covid_regime` | `year` | `year == 2020` (agrees exactly with `year_note`) |
| `pop`, `pop_universe`, `denom_source`, `rate_recomputed_per100k` | — | external denominators (Q4) |
| `ehe_county`, `ehe_rural_state`, `ehe_any` | — | official HHS list (Phase 1 download) |
| dropped | `geo_level` (constant), `indicator` (label), `year_note` (redundant) | |
| kept as provenance | `source_file` | |

Proposed additions to the §4.2 schema: `not_available` (bool; distinguishes "no such unit / not released" from suppression) and
`cases_lo`, `cases_hi` (censoring bounds: equal to `cases` when published, 1 and 4 when suppressed, NULL when not available).

## 4. Open questions for Seth (recommendation first)

**Q1. Where do outputs go, given `Data/` = `data/`?** Recommend: you move the parquet to `Data/raw/atlas_all.parquet` (one drag
in Finder; I won't move raw data myself). Then `ATLASPLUS_DIR = data/raw` and the §5 layout works unchanged.

**Q2. Alabama HIV.** Recommend: you re-export `AP HIV AL 08-24.csv` from AtlasPlus and rebuild the parquet. If Alabama truly
isn't released at county level, it becomes a supervertex — but that needs a state-level rate, which this file doesn't have either.

**Q3. Connecticut.** Recommend: keep `include_ct: false` for the panel/event study but do not leave a hole next to the New York
metro area in the complex — make CT a supervertex whose count is the sum of the nine planning regions. The alternative (splice the 2022
planning-region polygons into a 2020 map) is cleaner topologically but costs a mixed-vintage geography and pre-2020 denominators
for regions that the Census Bureau never published.

**Q4. Denominators.** `DENOMINATORS` is "unknown" and the file has no population. I need county population aged ≥ 13 for
2008–2024 (and all ages for STIs if those are ever used). Note the build prompt names intercensal 2010–2020 + Vintage 2025, which
leaves **2008–2009 uncovered** (needs the 2000–2010 intercensal series). Do you already have a harmonized file? If not, I'll propose
specific Census files at the start of Phase 1, and you will have to download them (my shell can't reach census.gov).

**Q5. Suppression handling (proposed change to §3.6).** `C_i = 0 ⇒ θ̂_i = m` discards real information on 35% of the panel and
is biased in a known direction: for a county whose expected count is 0.6, knowing `y ≥ 1` roughly doubles the posterior mean; for
a county expecting 12, knowing `y ≤ 4` cuts it sharply. Recommend the interval-censored version of the same gamma–Poisson model:
`θ̂_i = E[θ_i | 1 ≤ y_i ≤ 4]`, a finite mixture of `Gamma(a + k, b + n_i)` posteriors over `k = 1..4` with negative-binomial
weights, and prior moments `(m, A)` estimated with the censoring respected. Pooled windows sum the bounds (three suppressed years
⇒ `3 ≤ y ≤ 12`). Truly unavailable units keep `θ̂ = m`. Related consequence worth knowing now: peaks are large counties with
published counts, but **cols are often small counties**, so `prominence = f(peak) − f(col)` inherits most of its noise from the col
— and the col is the "control" in the fixed-pair design.

**Q6. Primary indicator.** Recommend `hiv_diagnoses` (2008–2024), with `hiv_prevalence` as a low-noise robustness surface
(16% suppressed, 6% zero). STIs stay out of v1.

**Q7. R.** I can write `r/*.R` but cannot run them or confirm INLA/sf/spdep/arrow/fixest are installed. Recommend you run
`Rscript -e 'sapply(c("INLA","sf","spdep","arrow","fixest"), requireNamespace, quietly=TRUE)'` and paste the result.

## 5. Resolutions (2026-11-11)
All seven questions are answered; see `docs/DECISIONS.md` "Gate 0 answers". F2 (Alabama) is resolved: the parquet now has
342,702 rows and all 50 states + DC + PR for HIV. Alabama HIV diagnoses: 570 of 1,139 county-years suppressed, 154 zeros,
smallest published non-zero count 5 — same pattern as the rest. The F7 noise table predates Alabama (+67 counties); it is
recomputed properly in Phase 2 once real denominators exist.
