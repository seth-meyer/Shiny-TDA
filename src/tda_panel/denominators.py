"""Population denominators, ages >= 13 (DECISIONS G0-4a: "option 3").

Two sources, both kept, every row tagged in `denom_source`:

  atlasplus_implied          pop = prevalence cases / prevalence rate x 1e5. This is CDC's own 13+ denominator, recovered
                             from the published rate (1 decimal => relative error ~ 0.05 / rate).
  atlasplus_implied_interp   same county, year without a published prevalence rate: log-linear interpolation between
                             implied years; flat (nearest year) beyond the first/last implied year.
  census_x_state_share       county has NO implied year at all: Census total population (co-est2020, all ages)
                             x the state's median 13+ share (share = implied 13+ / Census total, county medians).
  census_x_state_share_flat  same, for years outside the Census file's range: nearest Census year held flat.

`pop_total_census` (all ages) is carried alongside wherever the Census file has the county-year, so either base can be used.

# R: tidyr::pivot_longer() the Census file; dplyr::group_by(fips) |> mutate(zoo::na.approx(log(pop), rule = 2)).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

KEY = ["fips", "year"]
MIN_RATE_FOR_SHARE = 50.0      # implied pop is precise to <0.1% above this prevalence rate


def load_census_totals(path) -> pd.DataFrame:
    c = pd.read_csv(path, encoding="latin-1", dtype={"STATE": str, "COUNTY": str})
    c = c[c.SUMLEV == 50].assign(fips=lambda d: d.STATE + d.COUNTY)
    cols = [k for k in c.columns if k.startswith("POPESTIMATE") and len(k) == len("POPESTIMATE2010")]   # drops POPESTIMATE042020
    long = c.melt(id_vars="fips", value_vars=cols, var_name="year", value_name="pop_total_census")
    long["year"] = long.year.str[-4:].astype("int16")
    assert not long.duplicated(KEY).any() and (long.pop_total_census >= 0).all()
    return long


def implied_pop(prevalence: pd.DataFrame) -> pd.DataFrame:
    """Implied 13+ population from published prevalence rows (cases > 0 and rate > 0)."""
    ok = prevalence[(prevalence.cases > 0) & (prevalence.rate_published_per100k > 0)]
    return pd.DataFrame({"fips": ok.fips.values, "year": ok.year.values,
                         "pop_implied": (ok.cases.astype(float) / ok.rate_published_per100k * 1e5).values,
                         "prev_rate": ok.rate_published_per100k.values})


def build(panel: pd.DataFrame, census: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (denominators per fips-year, state share table)."""
    years = np.sort(panel.year.unique())
    grid = panel[["fips", "state_fips"]].drop_duplicates().merge(pd.DataFrame({"year": years}), how="cross")
    imp = implied_pop(panel[panel.indicator == "hiv_prevalence"])
    d = grid.merge(imp, on=KEY, how="left").merge(census, on=KEY, how="left")

    # --- tier 1/2: implied, then within-county interpolation in logs
    wide = np.log(d.pivot(index="fips", columns="year", values="pop_implied"))
    filled = wide.interpolate(axis=1, limit_area="inside").ffill(axis=1).bfill(axis=1)    # linear inside, flat outside
    d = d.merge(np.exp(filled).stack().rename("pop_interp").reset_index(), on=KEY, how="left")

    # --- tier 3/4: Census total x state median 13+ share
    s = d[(d.prev_rate >= MIN_RATE_FOR_SHARE) & d.pop_total_census.gt(0)].assign(share=lambda x: x.pop_implied / x.pop_total_census)
    county_share = s.groupby(["state_fips", "fips"]).share.median()
    state_share = county_share.groupby("state_fips").agg(share13_state=("median"), n_counties=("size")).reset_index()
    d = d.merge(state_share[["state_fips", "share13_state"]], on="state_fips", how="left")
    cw = d.pivot(index="fips", columns="year", values="pop_total_census")
    cflat = cw.ffill(axis=1).bfill(axis=1)
    d = d.merge(cflat.stack().rename("census_flat").reset_index(), on=KEY, how="left")

    pop = d.pop_implied.copy()
    src = pd.Series(np.where(pop.notna(), "atlasplus_implied", None), index=d.index, dtype="object")
    m = pop.isna() & d.pop_interp.notna()
    pop[m], src[m] = d.pop_interp[m], "atlasplus_implied_interp"
    m = pop.isna() & d.census_flat.notna() & d.share13_state.notna()
    pop[m] = d.census_flat[m] * d.share13_state[m]
    src[m] = np.where(d.pop_total_census[m].notna(), "census_x_state_share", "census_x_state_share_flat")
    out = d[["fips", "state_fips", "year", "pop_total_census"]].copy()
    out["pop"] = pop.round().astype("Int64")
    out["denom_source"] = src.astype("string")
    out["pop_universe"] = "13plus"
    out["pop_total_census"] = out.pop_total_census.astype("Int64")
    assert not out.duplicated(KEY).any()
    assert (out["pop"].dropna() > 0).all()
    return out, state_share
