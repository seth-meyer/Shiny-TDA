# Denominator check — NOT RUN

Blocked (DECISIONS G0-4): no population denominators are available yet, so `pop` and `rate_recomputed_per100k` are empty in
`Data/interim/panel_county_year.parquet` and the comparison with `rate_published_per100k` (tolerance 1%) cannot be made.

What the raw file does establish (see `docs/DATA_DICTIONARY.md`): the HIV rate denominator is ≈ 0.84 × the STI denominator for
the same county-year, consistent with ages ≥ 13 vs all ages. That is evidence about the age universe, not a check.
