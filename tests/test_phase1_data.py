"""Build prompt §7 tests 9–11 and 14, on the real artifacts. Skipped until `tda-panel build-panel/build-geo` have run."""
import json

import numpy as np
import pandas as pd
import pytest

from tda_panel import complexes as cx
from tda_panel import config as config_mod
from tda_panel import ehe as ehe_mod
from tda_panel import fips as fips_mod

cfg = config_mod.load()
PANEL = cfg.data / "interim" / "panel_county_year.parquet"
needs_panel = pytest.mark.skipif(not PANEL.exists(), reason="run `tda-panel build-panel` first")


@needs_panel
def test_panel_keys_and_fips():                              # test 9 (pop/rate parts wait for denominators, G0-4)
    p = pd.read_parquet(PANEL)
    assert not p.duplicated(["fips", "year", "indicator"]).any()
    assert p.fips.str.fullmatch(r"\d{5}").all() and (p.state_fips == p.fips.str[:2]).all()
    assert p.groupby(["indicator", "fips"]).year.nunique().nunique() == 1          # balanced
    assert (p.cases.isna() == p.obs_status.isin(["suppressed", "not_available"])).all()
    assert (p.covid_regime == (p.year == 2020)).all()
    assert not p.fips.str.startswith("09").any()             # include_ct: false


@needs_panel
def test_suppressed_hiv_counts_are_bounded_1_to_4():
    p = pd.read_parquet(PANEL)
    s = p[p.suppressed]
    assert (s.cases_lo == 1).all() and (s.cases_hi == 4).all()
    pub = p[p.cases.notna()]
    assert ((pub.cases == 0) | (pub.cases >= 5)).all()       # the empirical basis of G0-5


def test_ehe_list_counts():                                  # test 10
    ehe = ehe_mod.load_ehe(cfg.ref / "ehe_phase1.csv")
    assert ehe.type.value_counts().to_dict() == {"county": 48, "state": 7, "district": 1, "municipio": 1}
    assert set(ehe.fips[ehe.type == "district"]) == {"11001"}


@needs_panel
def test_ehe_flags():
    p = pd.read_parquet(PANEL).drop_duplicates("fips")
    assert p.ehe_county.sum() == 50                           # 48 + DC + San Juan, all present in the panel
    assert p[p.ehe_rural_state].state_abbr.nunique() == 7
    assert (p.ehe_any == (p.ehe_county | p.ehe_rural_state)).all()


def test_crosswalk_rows_all_applied_and_nothing_unmapped():   # test 11
    cw = fips_mod.load_crosswalk(cfg.ref / "fips_crosswalk.csv")
    log = pd.read_csv(cfg.path("reports", "fips_crosswalk_log.csv"), dtype=str)
    assert set(log.from_fips) == set(cw.from_fips)


def test_harmonize_refuses_unmapped_and_published_splits():
    cw = pd.DataFrame({"from_fips": ["00001", "00001"], "to_fips": ["00002", "00003"], "action": ["retire_split"] * 2})
    df = pd.DataFrame({"fips": ["00001", "00002"], "cases": [pd.NA, 3]})
    out, _ = fips_mod.harmonize(df, cw, {"00002", "00003"})
    assert list(out.fips) == ["00002"]
    with pytest.raises(ValueError):                           # a published count cannot be silently split or dropped
        fips_mod.harmonize(df.assign(cases=[7, 3]), cw, {"00002", "00003"})
    with pytest.raises(ValueError):                           # unmapped FIPS
        fips_mod.harmonize(pd.DataFrame({"fips": ["99999"], "cases": [1]}), cw.iloc[:0], {"00002"})


def test_fixed_pair_window_does_not_overlap_selection_years():   # test 14
    y = cfg["years"]
    lo, hi = y["pre_period_window"]
    assert not set(range(lo, hi + 1)) & set(y["ehe_selection_years"])


@pytest.mark.parametrize("geo", ["national_conus", "state_06"])
def test_geography_is_a_valid_connected_complex(geo):
    d = cfg.data / "derived" / "geo" / geo
    if not (d / "vertices.parquet").exists():
        pytest.skip("run `tda-panel build-geo` first")
    v, e, t = (pd.read_parquet(d / f"{k}.parquet") for k in ("vertices", "edges", "triangles"))
    assert (v.vertex_index == np.arange(len(v))).all() and v.fips.is_monotonic_increasing and v.fips.is_unique
    assert (e.i < e.j).all() and not e.duplicated(["i", "j"]).any()
    nerve = t[t.in_nerve]
    assert set(map(tuple, nerve[["i", "j", "k"]].values)) <= set(map(tuple, t[t.in_flag][["i", "j", "k"]].values))
    b0, b1 = cx.betti_numbers(len(v), e[["i", "j"]].values, nerve[["i", "j", "k"]].values)
    assert (b0, b1) == (1, 0)                                 # a connected land mass with no structural hole


@needs_panel
def test_every_conus_vertex_has_panel_data_or_is_a_supervertex():
    d = cfg.data / "derived" / "geo" / "national_conus"
    if not (d / "vertices.parquet").exists():
        pytest.skip("run `tda-panel build-geo` first")
    v = pd.read_parquet(d / "vertices.parquet")
    p = set(pd.read_parquet(PANEL, columns=["fips"]).fips)
    assert set(v.fips[~v.is_supervertex]) <= p
    assert v.fips[v.is_supervertex].tolist() == ["09000"]
