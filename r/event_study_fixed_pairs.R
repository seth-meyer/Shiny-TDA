# Event study on fixed peak-col pairs (build prompt §3.7; DECISIONS D8, G4-c).  STATUS: SKETCH, NOT RUN by Claude.
# A working starting point with comments, not a final specification.
#
#   Rscript r/event_study_fixed_pairs.R            # from the project root
#
# Outcome:  prominence_pt = f_t(peak) - f_t(col) for pair p DEFINED in 2012-2014 and held fixed.
# Model:    prominence_pt = a_p + g_t + sum_k beta_k * 1[event_time = k] * treat_diff_p + e_pt
#           treat_diff_p = 1[peak is an EHE county] - 1[col is an EHE county]  (never -1 in these data: no col-only-treated pair)
# Reading:  beta_k < 0 after 2020 = treated hotspots flattening relative to their saddle. Diagnoses are not incidence:
#           the Diagnose pillar should RAISE diagnoses first, so beta_k > 0 early on can mean the programme is working.
# Python side: `uv run tda-panel pairs` writes the two parquet files read here (pandas DataFrame.to_parquet()).

suppressPackageStartupMessages({ library(arrow); library(dplyr); library(fixest) })

geo    <- "national_conus"
pairs  <- read_parquet(file.path("Data", "derived", "pairs", sprintf("fixed_pairs_%s.parquet", geo)))
panel  <- read_parquet(file.path("Data", "derived", "pairs", sprintf("pair_panel_%s.parquet", geo))) |>
  left_join(select(pairs, pair_id, peak_ehe_county, col_ehe_county, rule_pop13_ge_20000, rule_pop13_ge_50000, rule_expected_ge_5,
                   col_published_at_definition, col_published_every_year, graph_distance, z_at_definition),
            by = "pair_id")

# ---- choices to make explicit (each is a robustness axis, not a default to trust) -------------------------------------
W          <- 1L                    # 1 = annual surfaces; 3 = trailing 3-year windows (then drop window_straddles_start years)
PEAK_RULE  <- "none"                # G4-a toggles: "none" | "rule_pop13_ge_20000" | "rule_pop13_ge_50000" | "rule_expected_ge_5"
DROP_2020  <- TRUE                  # D9: 2020 is its own regime

d <- panel |> filter(window == W)
if (PEAK_RULE != "none") d <- d |> filter(.data[[PEAK_RULE]])
if (DROP_2020)           d <- d |> filter(!covid_regime)
if (W > 1)               d <- d |> filter(!window_straddles_start)

# ref = -1 is 2019. With DROP_2020 the first post year is event_time = 1 (2021).
es <- function(y, data) feols(as.formula(sprintf("%s ~ i(event_time, treat_diff, ref = -1) | pair_id + year", y)),
                              data = data, cluster = ~state_fips_peak)

m_main <- es("prominence", d)        # posterior-mean surface
m_lo   <- es("prominence_sup1", d)   # G4-c: every suppressed count at its lower bound
m_hi   <- es("prominence_sup4", d)   # G4-c: every suppressed count at its upper bound

# G4-c robustness that does NOT redefine pairs:
m_colpub   <- es("prominence", filter(d, col_published_at_definition))     # the rejected restriction, as a check
m_adjacent <- es("prominence", filter(d, graph_distance == 1))             # pairs that really are neighbours (border-pair reading)
m_holds    <- es("prominence", filter(d, pairing_holds))                   # CAUTION: conditions on a post-treatment outcome; descriptive only

etable(m_main, m_lo, m_hi, m_colpub, m_adjacent, headers = c("main", "sup = 1", "sup = 4", "col published", "adjacent"))
iplot(list(m_main, m_lo, m_hi), main = "Fixed-pair event study: prominence, treated-peak pairs vs untreated pairs")

# Things this sketch does not do and the final version must:
#  - pre-trend test (joint F on event_time < -1) and a statement of how many treated pairs identify each coefficient
#  - inference: 32 treated pairs in ~20 states -> wild cluster bootstrap (fwildclusterboot) rather than plain CRSE
#  - regression to the mean: pairs are defined in 2012-2014, but EHE status was assigned on 2016-2017 counts, so pre-period
#    coefficients for 2016-2017 are expected to be positive for treated peaks; show them, do not hide them
#  - status changes at the col: add i(col_status) or restrict to pair-years with col_published as a sensitivity
