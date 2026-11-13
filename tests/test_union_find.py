"""Union-find H0 (`prominence.superlevel_h0`) without GUDHI: hand-worked examples, then the stored GUDHI diagrams as the oracle.
The property tests against a live GUDHI are in test_prominence.py (they skip where GUDHI is not installed).

# R: testthat::expect_setequal() on the (peak, col) pairs.
"""
import numpy as np
import pandas as pd
import pytest

from tda_panel import merge_tree as mt
from tda_panel import prominence as pr


def h0(f, edges):
    return pr.superlevel_h0(np.asarray(f, dtype=float), np.asarray(edges, dtype=int).reshape(-1, 2))


def pairs(res):
    return sorted(zip(res.pairs.peak.astype(int), res.pairs.col.astype(int)))


def test_path_with_two_peaks():
    # 0(5) - 1(1) - 2(3): the lower peak 2 dies at the col 1; prominence 3 - 1 = 2, not 1 - 3.
    res = h0([5.0, 1.0, 3.0], [(0, 1), (1, 2)])
    assert pairs(res) == [(2, 1)] and res.pairs.persistence.tolist() == [2.0]
    assert res.essential.peak.tolist() == [0] and res.essential.death.tolist() == [-np.inf]
    assert (res.pairs.birth >= res.pairs.death).all()                                   # superlevel storage
    assert mt.tree_signature(res) == frozenset({(2, 0)})


def test_shift_leaves_persistence_and_pairing_unchanged():                              # §3.4
    f, e = np.array([5.0, 1.0, 3.0, 0.5, 4.0]), [(0, 1), (1, 2), (2, 3), (3, 4)]
    a, b = h0(f, e), h0(f + 7.25, e)
    assert pairs(a) == pairs(b) and np.allclose(sorted(a.pairs.persistence), sorted(b.pairs.persistence))
    assert np.allclose(sorted(b.pairs.birth), sorted(a.pairs.birth + 7.25))


def test_raising_a_peak_raises_its_prominence_one_for_one():                            # §3.5 linear response
    f, e = np.array([5.0, 1.0, 3.0]), [(0, 1), (1, 2)]
    g = f.copy()
    g[2] += 0.4                                                                         # perturb the peak, not its col
    assert h0(g, e).pairs.persistence.tolist() == pytest.approx([2.4]) and pairs(h0(g, e)) == pairs(h0(f, e))


def test_ties_isolated_and_disconnected():
    res = h0([3.0, 1.0, 2.0, 5.0], [(0, 1)])                                            # components {0, 1}, {2}, {3}
    assert sorted(res.essential.peak) == [0, 2, 3] and len(res.pairs) == 0
    res = h0([2.0, 2.0, 2.0], [(0, 1), (1, 2), (0, 2)])                                 # all tied: the lowest index is the peak
    assert res.essential.peak.tolist() == [0] and len(res.pairs) == 0
    res = h0([2.0, 0.0, 2.0], [(0, 1), (1, 2)])                                         # tied peaks: lower index is the elder
    assert pairs(res) == [(2, 1)] and res.essential.peak.tolist() == [0]
    res = h0([1.0, 1.0], [(0, 1), (0, 1), (1, 0)])                                      # duplicate edges
    assert len(res.pairs) == 0
    assert len(h0([1.0], []).essential) == 1
    with pytest.raises(ValueError):
        h0([1.0, np.nan], [(0, 1)])


def test_three_components_meet_at_one_vertex_in_any_neighbour_order():
    for e in ([(0, 1), (0, 2), (0, 3)], [(0, 3), (0, 2), (0, 1)]):
        res = h0([0.0, 5.0, 4.0, 3.0], e)
        assert pairs(res) == [(2, 0), (3, 0)] and mt.tree_signature(res) == frozenset({(2, 1), (3, 1)})


def test_same_diagram_different_merge_trees():                                          # §3.3 example
    e = [(0, 1), (1, 2), (2, 3), (3, 4)]
    r1, r2 = h0([10.0, 4.0, 8.0, 5.0, 6.0], e), h0([8.0, 4.0, 10.0, 5.0, 6.0], e)
    d = lambda r: sorted(zip(r.pairs.birth, r.pairs.death))
    assert d(r1) == d(r2) == [(6.0, 5.0), (8.0, 4.0)]
    assert mt.tree_signature(r1) == frozenset({(4, 2), (2, 0)}) and mt.tree_signature(r2) == frozenset({(4, 2), (0, 2)})


def test_agrees_with_every_stored_gudhi_diagram_for_california():
    """The stored diagrams were computed by GUDHI on the full 2-complex. H0 depends only on the graph, so the union-find must
    reproduce every (peak, col) pair, in every year, ties included."""
    from tda_panel import config as cfg_mod
    from tda_panel import vineyards as vy
    try:
        cfg = cfg_mod.load()
        t = vy.merge_trees(cfg, "state:06", "eb_global", 1)                            # raises on any disagreement
    except FileNotFoundError:
        pytest.skip("Data/derived not built")
    assert set(t.columns) >= {"year", "indicator", "child_peak_fips", "parent_peak_fips", "merge_level", "col_fips"}
    assert not t.duplicated(["indicator", "year", "child_peak_fips"]).any()             # each finite class is a child exactly once
