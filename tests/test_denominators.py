"""Denominators: implied 13+ primary, Census x state share as fill (DECISIONS G0-4a)."""
import numpy as np
import pandas as pd
import pytest

from tda_panel import config as config_mod
from tda_panel import denominators as den


def _toy():
    rows = []
    def add(fips, year, cases, rate):
        rows.append({"fips": fips, "state_fips": fips[:2], "year": year, "indicator": "hiv_prevalence",
                     "cases": cases, "rate_published_per100k": rate})
    for y, (c, r) in zip(range(2010, 2015), [(100, 100.0), (None, None), (None, None), (133, 100.0), (None, None)]):
        add("01001", y, c, r)                       # implied 100,000 in 2010 and 133,000 in 2013
    for y in range(2010, 2015):
        add("01003", y, None, None)                 # never published -> Census x state share
    panel = pd.DataFrame(rows)
    panel["cases"] = panel.cases.astype("Int64")
    census = pd.DataFrame({"fips": ["01001"] * 3 + ["01003"] * 3, "year": [2010, 2011, 2012] * 2,
                           "pop_total_census": [125_000, 125_000, 125_000, 10_000, 11_000, 12_000]})
    return panel, census


def test_tiers_and_tags():
    out, share = den.build(*_toy())
    a = out[out.fips == "01001"].set_index("year")
    assert a.loc[2010, "pop"] == 100_000 and a.loc[2010, "denom_source"] == "atlasplus_implied"
    assert a.loc[2011, "denom_source"] == "atlasplus_implied_interp"
    # log-linear: geometric interpolation between 100k (2010) and 133k (2013)
    assert a.loc[2011, "pop"] == round(100_000 * (1.33) ** (1 / 3))
    assert a.loc[2014, "pop"] == 133_000            # flat beyond the last implied year
    assert share.share13_state.iloc[0] == pytest.approx(0.8)     # 100,000 / 125,000
    b = out[out.fips == "01003"].set_index("year")
    assert b.loc[2011, "pop"] == 8_800 and b.loc[2011, "denom_source"] == "census_x_state_share"
    assert b.loc[2014, "pop"] == 9_600 and b.loc[2014, "denom_source"] == "census_x_state_share_flat"   # 2012 held flat


def test_real_panel_denominators():
    cfg = config_mod.load()
    f = cfg.data / "interim" / "panel_county_year.parquet"
    if not f.exists():
        pytest.skip("run `tda-panel build-panel` first")
    p = pd.read_parquet(f)
    non_ak = p[p.state_fips != "02"]
    assert bool(non_ak["pop"].notna().all()) and bool(non_ak.denom_source.notna().all())
    assert bool((non_ak["pop"].astype("int64") > 0).all())
    assert non_ak.groupby(["fips", "year"])["pop"].nunique().max() == 1             # same denominator for both indicators
    dx = p[(p.indicator == "hiv_diagnoses") & p.cases.fillna(0).gt(0) & p.rate_published_per100k.ge(10)
           & p.denom_source.fillna("").eq("atlasplus_implied")]
    assert len(dx) > 5000
    rel = dx.rate_recomputed_per100k / dx.rate_published_per100k
    assert ((rel - 1).abs() <= 0.01).all()          # test 9: rate-recompute tolerance, where rounding cannot explain a miss
