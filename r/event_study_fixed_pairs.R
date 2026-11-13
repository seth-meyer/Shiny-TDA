# Event study on fixed peak-col pairs (build prompt §3.7; DECISIONS D8, G4-c, P5-c, P5-j).
# First run by Seth 2026-11-13 (output: reports/event_study_fixed_pairs_w1.txt). This version adds the joint pre-trend
# tests, the treated-pair counts, f(peak) and f(col) as separate outcomes, and writes everything for the app.
# The additions have NOT been run by Claude (no R in Claude's shell): read the printed tables before trusting the files.
#
#   Rscript r/event_study_fixed_pairs.R            # from the project root; W = 1 (annual)
#   Rscript r/event_study_fixed_pairs.R 3          # trailing 3-year windows
#
# Outcome:  prominence_pt = f_t(peak) - f_t(col) for pair p DEFINED in 2012-2014 and held fixed.
# Model:    y_pt = a_p + g_t + sum_k beta_k * 1[event_time = k] * treat_diff_p + e_pt
#           treat_diff_p = 1[peak is an EHE county] - 1[col is an EHE county]  (never -1 in these data: no col-only-treated pair)
# Reading:  beta_k < 0 after 2020 = treated hotspots flattening relative to their saddle. Diagnoses are not incidence:
#           the Diagnose pillar should RAISE diagnoses first, so beta_k > 0 early on can mean the programme is working.
# Because prominence = f_peak - f_col exactly, beta_k(prominence) = beta_k(f_peak) - beta_k(f_col) in the same sample:
# the two extra regressions show which side of the pair a coefficient comes from.
# Python side: `uv run tda-panel pairs` writes the two parquet files read here (pandas DataFrame.to_parquet()).

suppressPackageStartupMessages({ library(arrow); library(dplyr); library(fixest) })

args   <- commandArgs(trailingOnly = TRUE)
geo    <- "national_conus"
pairs  <- read_parquet(file.path("Data", "derived", "pairs", sprintf("fixed_pairs_%s.parquet", geo)))
panel  <- read_parquet(file.path("Data", "derived", "pairs", sprintf("pair_panel_%s.parquet", geo))) |>
  left_join(select(pairs, pair_id, peak_ehe_county, col_ehe_county, rule_pop13_ge_20000, rule_pop13_ge_50000, rule_expected_ge_5,
                   col_published_at_definition, col_published_every_year, graph_distance, z_at_definition),
            by = "pair_id")

# ---- choices to make explicit (each is a robustness axis, not a default to trust) -------------------------------------
W          <- if (length(args) >= 1) as.integer(args[1]) else 1L   # 1 = annual surfaces; 3 = trailing 3-year windows
PEAK_RULE  <- "none"                # G4-a toggles: "none" | "rule_pop13_ge_20000" | "rule_pop13_ge_50000" | "rule_expected_ge_5"
DROP_2020  <- TRUE                  # D9: 2020 is its own regime
REF        <- -1L                   # reference event time (2019)
PRE_START  <- 2012L                 # P5-n: first year of the restricted pre-period used by the *_2012 specifications

d <- panel |> filter(window == W)
if (PEAK_RULE != "none") d <- d |> filter(.data[[PEAK_RULE]])
if (DROP_2020)           d <- d |> filter(!covid_regime)
if (W > 1)               d <- d |> filter(!window_straddles_start)

es <- function(y, data) feols(as.formula(sprintf("%s ~ i(event_time, treat_diff, ref = %d) | pair_id + year", y, REF)),
                              data = data, cluster = ~state_fips_peak)

# name = list(outcome, data, label). Every specification is the same regression on a different outcome or sample.
specs <- list(
  main      = list("prominence",      d,                                      "main"),
  sup1      = list("prominence_sup1", d,                                      "suppressed = 1"),          # G4-c bounds
  sup4      = list("prominence_sup4", d,                                      "suppressed = 4"),
  colpub    = list("prominence",      filter(d, col_published_at_definition), "col published"),           # the rejected restriction, as a check
  adjacent  = list("prominence",      filter(d, graph_distance == 1),         "adjacent pairs"),          # border-pair reading
  f_peak    = list("f_peak",          d,                                      "f(peak) only"),            # which side moves?
  f_col     = list("f_col",           d,                                      "f(col) only"),
  # P5-n (Seth, option c): f(peak) on PRE_START onward is the main outcome going forward. The start year was chosen AFTER
  # seeing that the 2008-2011 coefficients fail pre-trends, so this is a specification search and must be reported as one.
  # The full-period f_peak row above stays in every table for that reason. prom_2012 is prominence on the same sample.
  f_peak_2012 = list("f_peak",        filter(d, year >= PRE_START),           sprintf("f(peak), %d onward", PRE_START)),
  prom_2012   = list("prominence",    filter(d, year >= PRE_START),           sprintf("prominence, %d onward", PRE_START))
)
models <- lapply(specs, function(s) es(s[[1]], s[[2]]))

etable(models, headers = vapply(specs, function(s) s[[3]], ""))

# ---- coefficients, with the number of pairs behind each ---------------------------------------------------------------
# Coefficient names look like "event_time::-12:treat_diff"; the integer between "::" and ":treat_diff" is the event time.
event_time_of <- function(nm) as.integer(sub("^event_time::(-?[0-9]+):treat_diff$", "\\1", nm))

coef_table <- bind_rows(lapply(names(models), function(nm) {
  m  <- models[[nm]]
  ct <- as.data.frame(coeftable(m))
  ci <- as.data.frame(confint(m))
  dat <- specs[[nm]][[2]]
  n_pairs <- dat |> group_by(event_time) |>
    summarise(n_pairs = n_distinct(pair_id), n_treated_pairs = n_distinct(pair_id[treat_diff != 0]), .groups = "drop")
  tibble(spec = nm, label = specs[[nm]][[3]], outcome = specs[[nm]][[1]], window = W, geo_id = geo,
         event_time = event_time_of(rownames(ct)), estimate = ct[["Estimate"]], se = ct[["Std. Error"]],
         p_value = ct[["Pr(>|t|)"]], ci_lo = ci[[1]], ci_hi = ci[[2]], n_obs = nobs(m)) |>
    left_join(n_pairs, by = "event_time")
})) |>
  mutate(year = event_time + 2020L, post = event_time > 0L)
stopifnot(!anyNA(coef_table$event_time))          # the name pattern above must match every coefficient

# ---- joint tests ------------------------------------------------------------------------------------------------------
# H0 (pre):  every beta_k with k < REF is 0  -> parallel pre-trends.   H0 (post): every beta_k with k > 0 is 0.
# wald() takes a regular expression over coefficient names. Cluster-robust, but with ~20 treated clusters it over-rejects;
# treat a small p-value as a warning, and a large one as weak reassurance.
joint <- function(m, pattern) {
  w <- tryCatch(wald(m, keep = pattern, print = FALSE), error = function(e) NULL)
  keys <- c("stat", "p", "df1", "df2")
  if (is.null(w)) return(setNames(rep(NA_real_, 4), keys))
  # wald() also returns the vcov label (a string), so unlist() would turn everything into text: take the four numbers by name.
  vapply(keys, function(k) as.numeric(w[[k]]), numeric(1))
}
tests <- bind_rows(lapply(names(models), function(nm) {
  pre  <- joint(models[[nm]], "^event_time::-")           # negative event times (the reference is not a coefficient)
  post <- joint(models[[nm]], "^event_time::[0-9]")       # positive event times
  tibble(spec = nm, label = specs[[nm]][[3]], outcome = specs[[nm]][[1]], window = W, geo_id = geo,
         test = c("pre", "post"), stat = c(pre[["stat"]], post[["stat"]]), p_value = c(pre[["p"]], post[["p"]]),
         df1 = c(pre[["df1"]], post[["df1"]]), df2 = c(pre[["df2"]], post[["df2"]]),
         n_obs = nobs(models[[nm]]),
         n_pairs = n_distinct(specs[[nm]][[2]]$pair_id),
         n_treated_pairs = n_distinct(specs[[nm]][[2]]$pair_id[specs[[nm]][[2]]$treat_diff != 0]),
         n_treated_clusters = n_distinct(specs[[nm]][[2]]$state_fips_peak[specs[[nm]][[2]]$treat_diff != 0]))
}))
cat("\nJoint tests (Wald, clustered by state of the peak):\n")
print(as.data.frame(tests |> mutate(across(c(stat, p_value), ~ round(.x, 4)))), row.names = FALSE)

# ---- identity check: beta(prominence) = beta(f_peak) - beta(f_col), coefficient by coefficient --------------------------
b_of <- function(sp) coef_table |> filter(spec == sp) |> select(event_time, estimate)
chk  <- b_of("main") |> rename(main = estimate) |>
  inner_join(rename(b_of("f_peak"), f_peak = estimate), by = "event_time") |>
  inner_join(rename(b_of("f_col"),  f_col  = estimate), by = "event_time") |>
  mutate(gap = main - (f_peak - f_col))
cat(sprintf("\nmax |beta(prominence) - (beta(f_peak) - beta(f_col))| = %.2e  (should be ~0)\n", max(abs(chk$gap))))

# ---- write for the app (arrow::write_parquet <-> pandas.read_parquet) ---------------------------------------------------
out_dir <- file.path("Data", "derived", "event_study")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
write_parquet(coef_table, file.path(out_dir, sprintf("event_study_coefs_%s_w%d.parquet", geo, W)))
write_parquet(tests,      file.path(out_dir, sprintf("event_study_tests_%s_w%d.parquet", geo, W)))
cat(sprintf("\nwrote %s/event_study_{coefs,tests}_%s_w%d.parquet\n", out_dir, geo, W))

pdf(file.path("reports", sprintf("event_study_fixed_pairs_w%d.pdf", W)), width = 9, height = 5.5)
iplot(models[c("main", "sup1", "sup4")], main = "Fixed-pair event study: prominence, treated-peak pairs vs untreated pairs")
iplot(models[c("main", "f_peak", "f_col")], main = "Same regression on prominence, f(peak) and f(col)")
invisible(dev.off())

# Still not done here, and required before any of this is a result:
#  - inference: 29-32 treated pairs in ~20 states -> wild cluster bootstrap (fwildclusterboot) rather than plain CRSE
#  - regression to the mean: pairs are defined in 2012-2014, but EHE status was assigned on 2016-2017 counts, so pre-period
#    coefficients for 2016-2017 (k = -4, -3) are expected to be positive for treated peaks; show them, do not hide them
#  - status changes at the col: add i(col_status) or restrict to pair-years with col_published as a sensitivity
#  - the Phase 5 parametric bootstrap of pair prominence
