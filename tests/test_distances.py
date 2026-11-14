"""Phase 5 distances (needs GUDHI: skipped where it is not installed) and the stored distance tables.

# R: TDA::bottleneck() / TDA::wasserstein() on two-column (birth, death) matrices.
"""
import numpy as np
import pandas as pd
import pytest

from tda_panel import config as cfg_mod


def test_distance_conventions():
    pytest.importorskip("gudhi")
    from tda_panel import distances as ds
    a = np.array([[3.0, 1.0], [2.0, 1.5]])                                  # stored superlevel: (birth, death), birth >= death
    assert ds.distance(a, a, "bottleneck") == 0 and ds.distance(a, a, "wasserstein2") == pytest.approx(0, abs=1e-9)
    b = a + np.array([[0.2, 0.0], [0.0, 0.0]])                              # one birth moves by 0.2
    assert ds.distance(a, b, "bottleneck") == pytest.approx(0.2) and ds.distance(a, b, "wasserstein2") == pytest.approx(0.2)
    # A common shift of 5 does NOT cost 5: once the shift exceeds half a class's persistence it is cheaper to send that class
    # to the diagonal. The distance saturates at max persistence / 2 = 1.0, which says nothing about shape: hence centering.
    assert ds.distance(a, a + 5.0, "bottleneck") == pytest.approx(1.0)
    assert ds.distance(a, a + 0.3, "bottleneck") == pytest.approx(0.3)      # below that point the shift is the distance
    lone = np.array([[2.0, 1.0]])                                           # a class with no counterpart goes to the diagonal: persistence / 2
    assert ds.distance(lone, np.empty((0, 2)), "bottleneck") == pytest.approx(0.5)
    assert ds.distance(a, b, "bottleneck") == ds.distance(b, a, "bottleneck")
    with pytest.raises(ValueError):
        ds.distance(a, b, "euclid")
    h = np.array([0.0, 0.1, -0.05, 0.02])                                   # stability: d_B(Dgm f, Dgm (f + h)) <= max |h|
    from tda_panel import persistence as ps
    f, e = np.array([5.0, 1.0, 3.0, 0.5]), np.array([[0, 1], [1, 2], [2, 3]])
    pts = lambda v: (lambda p: np.column_stack([p.birth, p.death]))(ps.lower_star_pairs(v, e, np.empty((0, 3), dtype=int)).query("dim == 0 and not essential"))
    assert ds.distance(pts(f), pts(f + h), "bottleneck") <= np.abs(h).max() + 1e-12


@pytest.fixture(scope="module")
def stored():
    cfg = cfg_mod.load()
    f = cfg.data / "derived" / "distances" / "distances_state_06_eb_global_w1.parquet"
    if not f.exists():
        pytest.skip("run `tda-panel distances` first")
    return pd.read_parquet(f), pd.read_parquet(cfg.data / "derived" / "distances" / "robustness_complex_national_conus.parquet")


def test_stored_distances_form_a_metric_table(stored):
    d, _ = stored
    assert set(d.metric) == {"bottleneck", "wasserstein2", "essential_shift"} and set(d.dim) == {0, 1} and d.centered.all()
    assert (d.a <= d.b).all() and (d.value >= 0).all() and (d.value[d.a == d.b] == 0).all()
    assert not d.duplicated(["indicator", "dim", "metric", "a", "b"]).any()
    assert set(d[d.metric == "essential_shift"].dim) == {0}
    x = d[(d.indicator == "hiv_diagnoses") & (d.dim == 0) & (d.metric == "bottleneck")].set_index(["a", "b"]).value
    years = sorted(set(d.a))
    g = lambda i, j: x[(min(i, j), max(i, j))]
    for i, j, k in [(years[0], years[5], years[10]), (years[2], years[3], years[16])]:
        assert g(i, k) <= g(i, j) + g(j, k) + 1e-9                          # triangle inequality
    w = d[(d.indicator == "hiv_diagnoses") & (d.dim == 0) & (d.metric == "wasserstein2")].set_index(["a", "b"]).value
    assert (w.reindex(x.index) >= x - 1e-9).all()                           # W2 (L-infinity ground) is never below the bottleneck distance


def test_stored_robustness(stored):
    _, r = stored
    assert set(r.variant) == {"flag", "rook"} and (r.bottleneck >= 0).all()
    assert (r[(r.variant == "flag") & (r.dim == 0)].bottleneck < 1e-9).all()   # extra triangles cannot change H0
    assert (r[(r.variant == "flag") & (r.dim == 0)].n_base == r[(r.variant == "flag") & (r.dim == 0)].n_variant).all()
    assert (r[(r.variant == "rook") & (r.dim == 0)].n_variant >= r[(r.variant == "rook") & (r.dim == 0)].n_base).all()   # fewer edges: no fewer peaks
