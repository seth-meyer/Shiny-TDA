"""Observation status is a unit-level datapoint (DECISIONS G0-8)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from tda_panel import suppression as sp


def _raw():
    S, N = sp.SUPPRESSED_LABEL, sp.NOT_AVAILABLE_LABEL
    rows = [  # fips, year, cases, flag
        ("01001", 2008, 7, None), ("01001", 2009, None, S), ("01001", 2010, None, S), ("01001", 2011, 0, None),
        ("01003", 2008, None, N), ("01003", 2009, 0, None), ("01003", 2010, 0, None), ("01003", 2011, 0, None),
    ]
    df = pd.DataFrame(rows, columns=["fips", "year", "cases", "cases_flag"])
    df["cases"] = df.cases.astype("float64")
    return df.assign(disease="hiv_diagnoses", state="AL", geography="X County, AL", source_file="AP HIV AL.csv")


def test_every_row_gets_exactly_one_status():
    u = sp.build_unit_table(_raw())
    assert list(u.obs_status.astype(str)) == ["positive", "suppressed", "suppressed", "zero",
                                               "not_available", "zero", "zero", "zero"]


def test_censor_bounds():
    u = sp.build_unit_table(_raw()).set_index(["fips", "year"])
    assert (u.loc[("01001", 2009), ["cases_lo", "cases_hi"]] == [1, 4]).all()
    assert (u.loc[("01001", 2008), ["cases_lo", "cases_hi"]] == [7, 7]).all()
    assert u.loc[("01003", 2008), ["cases_lo", "cases_hi"]].isna().all()
    ok = u.cases_lo.notna()
    assert (u.cases_lo[ok] <= u.cases_hi[ok]).all()


def test_transitions_and_runs():
    u = sp.build_unit_table(_raw())
    a = u[u.fips == "01001"]
    assert list(a.status_changed) == [False, True, False, True]
    assert list(a.run_length) == [1, 1, 2, 1]
    T = sp.transition_matrix(u, "hiv_diagnoses", normalize=False)
    assert T.loc["suppressed", "suppressed"] == 1 and T.loc["suppressed", "zero"] == 1 and T.values.sum() == 6


def test_profile_labels():
    p = sp.county_profile(sp.build_unit_table(_raw())).set_index("fips")
    assert p.loc["01001", "profile"] == "all_three" and p.loc["01001", "longest_suppressed_run"] == 2
    assert p.loc["01003", "profile"] == "always_zero" and p.loc["01003", "n_switches"] == 1


def test_inconsistent_row_is_an_error_not_a_guess():
    bad = _raw(); bad.loc[0, "cases_flag"] = sp.SUPPRESSED_LABEL     # a count AND a suppression flag
    with pytest.raises(ValueError):
        sp.build_unit_table(bad)
