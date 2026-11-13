"""Spike-report helpers (Phase 4)."""
import numpy as np
import pandas as pd
import pytest

from tda_panel import spike


class _G:                                                      # minimal stand-in for spike.Geo: a path 0 - 1 - 2 - 3 - 4
    nb = [[1], [0, 2], [1, 3], [2, 4], [3]]


def test_dominating_peak_is_the_highest_vertex_reachable_without_descending():
    f = np.array([5.0, 1.0, 3.0, 2.0, 4.0])
    assert spike.dominating_peak(_G, f, 3) == 4                # from the vertex at 2: can reach 3 (f=3) and 4 (f=4), not past the 1
    assert spike.dominating_peak(_G, f, 1) == 0                # from the lowest vertex everything is reachable
    assert spike.dominating_peak(_G, f, 2) == 2                # a peak dominates itself
    assert spike.dominating_peak(_G, f, 0) == 0


def test_raw_surface_is_finite_with_zeros_and_missing_units():
    s = pd.DataFrame({"cases_lo": [0, 1, 10, None], "cases_hi": [0, 4, 10, None], "pop_observed": [1000.0, 2000.0, 5000.0, 0.0],
                      "imputed": [False, False, False, True], "m_pooled": [1e-4] * 4})
    f = spike.raw_surface(s)
    assert np.isfinite(f).all()
    assert f[0] == pytest.approx(np.log(0.5 / 1000 * 1e5)) and f[1] == pytest.approx(np.log(3.0 / 2000 * 1e5))
    assert f[3] == pytest.approx(np.log(1e-4 * 1e5))


def test_rule_masks():
    t = pd.DataFrame({"peak_pop13": [5_000.0, 60_000.0], "peak_expected": [1.0, 9.0], "z": [1.0, 3.0], "peak_status": ["suppressed", "positive"]})
    assert spike.rule_mask(t, "none").tolist() == [True, True]
    assert spike.rule_mask(t, "pop>=20000").tolist() == [False, True]
    assert spike.rule_mask(t, "expected>=5").tolist() == [False, True]
    assert spike.rule_mask(t, "z>=2").tolist() == [False, True]
    assert spike.rule_mask(t, "peak published").tolist() == [False, True]
    with pytest.raises(ValueError):
        spike.rule_mask(t, "nonsense")
