"""Stored diagrams obey the storage convention (build prompt §3.1, test 1). Runs without GUDHI."""
import numpy as np
import pandas as pd
import pytest

from tda_panel import config as config_mod

cfg = config_mod.load()
FILES = sorted((cfg.data / "derived" / "diagrams").glob("diagrams_*.parquet"))


@pytest.mark.skipif(not FILES, reason="run `tda-panel persist` first")
@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_stored_diagram_conventions(path):
    d = pd.read_parquet(path)
    fin, ess = d[~d.essential], d[d.essential]
    assert (fin.persistence >= 0).all() and (fin.birth >= fin.death).all()
    assert np.allclose(fin.persistence, fin.birth - fin.death)
    assert (ess.death == -np.inf).all() and (ess.dim == 0).all()
    assert ess.groupby(["indicator", "year"]).size().eq(1).all()                  # connected, no structural holes
    assert not d.duplicated(["indicator", "year", "class_id"]).any()
    h0 = d[d.dim == 0]
    assert (h0.class_id == "H0:" + h0.birth_fips).all()
    assert h0[~h0.essential].death_fips.notna().all() and h0[~h0.essential].death_status.notna().all()
    assert set(d.birth_status.dropna()) <= {"positive", "zero", "suppressed", "not_available"}
    assert d.groupby(["indicator", "year"]).f_median.nunique().eq(1).all()
    # shift invariance in the stored data: centering moves births and deaths but not persistence
    assert np.allclose((fin.birth - fin.f_median) - (fin.death - fin.f_median), fin.persistence)
