"""Fixed pairs and the pair panel (build prompt §3.7, test 14; DECISIONS G4-c)."""
import numpy as np
import pandas as pd
import pytest

from tda_panel import config as config_mod
from tda_panel import fixed_pairs as fp

cfg = config_mod.load()
D = cfg.data / "derived" / "pairs"


def test_definition_window_guard():                            # test 14
    assert fp.assert_window_ok(cfg) == (2012, 2014)
    bad = config_mod.Config({**cfg.raw, "years": {**cfg["years"], "pre_period_window": [2015, 2017]}})
    with pytest.raises(AssertionError):
        fp.assert_window_ok(bad)


def test_graph_distance():
    e = np.array([[0, 1], [1, 2], [2, 3]])
    assert fp._graph_distance(5, e, 0, 3) == 3 and fp._graph_distance(5, e, 2, 2) == 0 and fp._graph_distance(5, e, 0, 4) == -1


@pytest.mark.parametrize("geo", ["national_conus", "state_06"])
def test_pair_panel_artifacts(geo):
    if not (D / f"pair_panel_{geo}.parquet").exists():
        pytest.skip("run `tda-panel pairs` first")
    P, X = pd.read_parquet(D / f"fixed_pairs_{geo}.parquet"), pd.read_parquet(D / f"pair_panel_{geo}.parquet")
    assert P.pair_id.is_unique and (P.defined_window == "2012-2014").all() and (P.prominence_at_definition > 0).all()
    assert (P.graph_distance >= 1).all()
    assert not X.duplicated(["pair_id", "year", "window"]).any()
    assert X.groupby("window").year.nunique().to_dict() == {1: 17, 3: 15}
    assert X.groupby(["window", "year"]).pair_id.nunique().eq(len(P)).all()            # every pair, every year, holding or not
    d = X[(X.window == 3) & (X.year == 2014)].merge(P[["pair_id", "prominence_at_definition"]], on="pair_id")
    assert np.allclose(d.prominence, d.prominence_at_definition) and d.pairing_holds.all()   # the definition row reproduces itself
    assert (X.D_diff == X.D_peak - X.D_col).all() and (X.loc[X.post == 0, ["D_peak", "D_col"]] == 0).all().all()
    assert (X.post == (X.year >= 2020)).all() and (X.event_time == X.year - 2020).all()
    assert set(X.col_status.unique()) <= {"positive", "zero", "suppressed", "not_available"}
    assert np.isfinite(X[["prominence", "prominence_sup1", "prominence_sup4"]]).all().all()
    assert (X.pairing_holds <= X.peak_is_still_a_peak).all()
