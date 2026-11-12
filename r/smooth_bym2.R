# BYM2 smoothing in R-INLA (optional; build prompt §3.6).  STATUS: WRITTEN, NOT RUN — INLA is not installable for the
# installed R version (DECISIONS G0-7). Treat as a sketch until it has been executed once.
#
# Install (when possible):
#   install.packages("INLA", repos = c(getOption("repos"), INLA = "https://inla.r-inla-download.org/R/stable"), dep = TRUE)
#
# Reads:  Data/derived/geo/<geo>/{vertices,edges}.parquet and Data/derived/smoothed/smoothed_eb_global_w<w>_<geo>.parquet
#         (the EB file is used only for its unit table: pop, cases_lo, cases_hi, obs_status)
# Writes: Data/derived/smoothed/smoothed_bym2_w<w>_<geo>.parquet with the same key columns plus theta_hat, theta_sd, f.
#
# Censoring: INLA's Poisson likelihood has no interval censoring. Two options, pick one and record it in DECISIONS:
#   (a) set suppressed counts to NA  -> INLA imputes from the spatial posterior (ignores the 1-4 information);
#   (b) family = "cenpoisson2" (interval-censored Poisson; check the current INLA docs for the exact argument names).
# Option (a) is coded below because it is certain to run.
#
# Python equivalent of the read/write steps: pd.read_parquet() / DataFrame.to_parquet().

suppressPackageStartupMessages({ library(arrow); library(dplyr); library(Matrix) })
stopifnot(requireNamespace("INLA", quietly = TRUE))

args   <- commandArgs(trailingOnly = TRUE)
geo    <- if (length(args) >= 1) args[1] else "national_conus"
window <- if (length(args) >= 2) as.integer(args[2]) else 3L
ind    <- if (length(args) >= 3) args[3] else "hiv_diagnoses"

d_geo  <- file.path("Data", "derived", "geo", geo)
verts  <- read_parquet(file.path(d_geo, "vertices.parquet"))
edges  <- read_parquet(file.path(d_geo, "edges.parquet"))
units  <- read_parquet(file.path("Data", "derived", "smoothed", sprintf("smoothed_eb_global_w%d_%s.parquet", window, geo))) |>
  filter(indicator == ind)

n <- nrow(verts)
W <- sparseMatrix(i = edges$i + 1L, j = edges$j + 1L, x = 1, dims = c(n, n))   # Python indices are 0-based
W <- W + t(W)
g_file <- tempfile(fileext = ".graph")
INLA::inla.write.graph(INLA::inla.read.graph(W), g_file)

fit_year <- function(df) {
  df <- df |> arrange(vertex_index)
  y  <- ifelse(df$obs_status %in% c("positive", "zero") & df$cases_lo == df$cases_hi, df$cases_lo, NA_real_)   # option (a)
  dat <- data.frame(y = y, E = df$pop_observed, idx = df$vertex_index + 1L)
  dat$E[dat$E <= 0] <- NA
  fit <- INLA::inla(
    y ~ 1 + f(idx, model = "bym2", graph = g_file, scale.model = TRUE, constr = TRUE,
              hyper = list(prec = list(prior = "pc.prec", param = c(1, 0.01)),
                           phi  = list(prior = "pc", param = c(0.5, 0.5)))),
    family = "poisson", data = dat, E = E,
    control.predictor = list(compute = TRUE, link = 1), control.compute = list(dic = TRUE, waic = TRUE))
  # with E supplied, the fitted values are relative to E, i.e. the rate theta per person-year
  df$theta_hat <- fit$summary.fitted.values$mean
  df$theta_sd  <- fit$summary.fitted.values$sd
  df$f         <- log(df$theta_hat * 1e5)
  df$smoothing_id <- "bym2"
  df
}

out <- units |> group_by(year) |> group_modify(~ fit_year(.x)) |> ungroup()
stopifnot(all(is.finite(out$f)))
write_parquet(out, file.path("Data", "derived", "smoothed", sprintf("smoothed_bym2_w%d_%s.parquet", window, geo)))
message(sprintf("wrote %d rows", nrow(out)))
