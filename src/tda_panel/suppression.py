"""Observation status as a first-class, unit-level datapoint (DECISIONS G0-8).

Every county-year-indicator gets exactly one `obs_status`:

    positive       a published count > 0   (for HIV this means >= 5)
    zero           a published count of 0
    suppressed     "Data suppressed"       (HIV: interval-censored, 1 <= y <= 4)
    not_available  "Data not available"    (no such unit that year, or not released)

The status is data, not a nuisance flag: it is carried into every downstream table so that the
spread, persistence and topological impact of suppression can be mapped and tracked.

# R: dplyr::case_when(), then count()/pivot_wider() for the summaries.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

STATUSES = ["positive", "zero", "suppressed", "not_available"]
SUPPRESSED_LABEL = "Data suppressed"
NOT_AVAILABLE_LABEL = "Data not available"
KEY = ["fips", "year", "indicator"]


def obs_status(cases: pd.Series, flag: pd.Series) -> pd.Series:
    """Classify each row. Raises if a row fits no category (never guess)."""
    out = pd.Series(pd.NA, index=cases.index, dtype="object")
    out[(cases > 0) & flag.isna()] = "positive"
    out[(cases == 0) & flag.isna()] = "zero"
    out[cases.isna() & (flag == SUPPRESSED_LABEL)] = "suppressed"
    out[cases.isna() & (flag == NOT_AVAILABLE_LABEL)] = "not_available"
    if out.isna().any():
        raise ValueError(f"{int(out.isna().sum())} rows have an unclassifiable (cases, flag) combination")
    return pd.Categorical(out, categories=STATUSES)


def censor_bounds(status: pd.Series, cases: pd.Series, lo: int = 1, hi: int = 4) -> pd.DataFrame:
    """[cases_lo, cases_hi]: the published count, [lo, hi] if suppressed, NA if not available."""
    s = pd.Series(status, index=cases.index).astype(str)
    c_lo = cases.where(s.isin(["positive", "zero"])).astype("Int64")
    c_hi = c_lo.copy()
    c_lo[s == "suppressed"] = lo
    c_hi[s == "suppressed"] = hi
    return pd.DataFrame({"cases_lo": c_lo, "cases_hi": c_hi})


def build_unit_table(raw: pd.DataFrame) -> pd.DataFrame:
    """Raw AtlasPlus long table -> one row per (fips, year, indicator) with its observation status."""
    df = raw.copy()
    dc = df.fips.isna() & df.source_file.str.contains(r"^AP \S+ DC ", regex=True)   # DC rows lost their ids (GATE0 F3)
    df.loc[dc, ["fips", "state", "geography"]] = ["11001", "DC", "District of Columbia, DC"]
    if df.fips.isna().any():
        raise ValueError("rows with NULL fips that are not identifiable as DC")
    out = pd.DataFrame({
        "fips": df.fips.astype(str),
        "state_abbr": df.state.astype(str),
        "county_name": df.geography.str.replace(r", [A-Z]{2}$", "", regex=True),
        "year": df.year.astype("int16"),
        "indicator": df.disease.astype(str),
        "cases": df.cases.astype("Int64"),
        "suppression_label": df.cases_flag,
    })
    out["obs_status"] = obs_status(df.cases, df.cases_flag)
    out = pd.concat([out, censor_bounds(out.obs_status, out.cases)], axis=1)
    if out.duplicated(KEY).any():
        raise ValueError("duplicate (fips, year, indicator)")
    out = out.sort_values(["indicator", "fips", "year"]).reset_index(drop=True)
    g = out.groupby(["indicator", "fips"], sort=False)
    out["prev_status"] = g.obs_status.shift(1)                 # R: dplyr::lag() within group
    out["status_changed"] = out.prev_status.notna() & (out.prev_status.astype(str) != out.obs_status.astype(str))
    run = (out.status_changed | out.prev_status.isna()).groupby([out.indicator, out.fips], sort=False).cumsum()
    out["run_length"] = out.groupby([out.indicator, out.fips, run], sort=False).cumcount() + 1   # years in current status so far
    return out


def county_profile(units: pd.DataFrame) -> pd.DataFrame:
    """One row per (indicator, fips): how a county behaves with respect to suppression over the panel."""
    n = units.pivot_table(index=["indicator", "fips"], columns="obs_status", values="year", aggfunc="size",
                          fill_value=0, observed=False).reindex(columns=STATUSES, fill_value=0)
    n.columns = [f"n_{c}" for c in n.columns]
    g = units.groupby(["indicator", "fips"])
    n["n_years"] = g.year.size()
    n["share_suppressed"] = n.n_suppressed / n.n_years
    n["n_switches"] = g.status_changed.sum()
    n["longest_suppressed_run"] = (units[units.obs_status == "suppressed"].groupby(["indicator", "fips"]).run_length.max()
                                   .reindex(n.index).fillna(0).astype(int))
    present = units[units.obs_status != "not_available"].groupby(["indicator", "fips"]).obs_status.agg(lambda s: set(s.astype(str)))
    def label(s):
        if not isinstance(s, set) or not s: return "never_available"
        if s == {"suppressed"}: return "always_suppressed"
        if s == {"zero"}: return "always_zero"
        if s == {"positive"}: return "always_positive"
        if "suppressed" not in s: return "zero_positive_mix"
        if s == {"zero", "suppressed"}: return "zero_suppressed_mix"
        if s == {"positive", "suppressed"}: return "suppressed_positive_mix"
        return "all_three"
    n["profile"] = present.reindex(n.index).map(label)
    meta = units.drop_duplicates(["indicator", "fips"]).set_index(["indicator", "fips"])[["state_abbr", "county_name"]]
    return meta.join(n).reset_index()


def transition_matrix(units: pd.DataFrame, indicator: str, normalize: bool = True) -> pd.DataFrame:
    """Year-to-year status transitions, rows = status in t-1, columns = status in t."""
    u = units[(units.indicator == indicator) & units.prev_status.notna()]
    return pd.crosstab(u.prev_status.astype(str), u.obs_status.astype(str),
                       normalize="index" if normalize else False).reindex(index=STATUSES, columns=STATUSES, fill_value=0)
