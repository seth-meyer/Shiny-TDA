"""Build prompt §7 tests 5 (tree half) and 6: union-find vs GUDHI. Skipped until Seth implements `superlevel_h0`."""
import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

gudhi = pytest.importorskip("gudhi")

from tda_panel import merge_tree as mt
from tda_panel import persistence as ps
from tda_panel import prominence as pr


def h0(f, edges):
    try:
        return pr.superlevel_h0(np.asarray(f, dtype=float), np.asarray(edges, dtype=int).reshape(-1, 2))
    except NotImplementedError:
        pytest.skip("superlevel_h0 is not implemented yet (UNION_FIND_MODE: seth_first)")


def gudhi_pairs(f, edges):
    p = ps.lower_star_pairs(np.asarray(f, dtype=float), np.asarray(edges, dtype=int).reshape(-1, 2), np.empty((0, 3), dtype=int))
    p = p[p.dim == 0]
    fin = sorted(zip(p[~p.essential].birth_vertex, p[~p.essential].death_vertex))
    return fin, sorted(p[p.essential].birth_vertex)


def check(f, edges):
    res = h0(f, edges)
    fin, ess = gudhi_pairs(f, edges)
    assert sorted(zip(res.pairs.peak.astype(int), res.pairs.col.astype(int))) == fin          # same peaks AND same cols
    assert sorted(res.essential.peak.astype(int)) == ess
    f = np.asarray(f, dtype=float)
    assert np.array_equal(res.pairs.birth.to_numpy(), f[res.pairs.peak.astype(int)])
    assert np.array_equal(res.pairs.death.to_numpy(), f[res.pairs.col.astype(int)])
    assert (res.pairs.persistence >= 0).all()
    assert sorted(res.merge_tree.child_peak.astype(int)) == sorted(res.pairs.peak.astype(int))   # each finite class is a child once
    assert np.array_equal(res.merge_tree.merge_level.to_numpy(), f[res.merge_tree.col.astype(int)])
    return res


@st.composite
def random_graph(draw, ties=False):
    n = draw(st.integers(1, 40))
    m = draw(st.integers(0, 3 * n))
    edges = [(draw(st.integers(0, n - 1)), draw(st.integers(0, n - 1))) for _ in range(m)]
    edges = [(a, b) for a, b in edges if a != b]               # may be disconnected, with isolated vertices and duplicates
    vals = st.integers(0, 4) if ties else st.floats(-10, 10, allow_nan=False)
    f = [float(draw(vals)) for _ in range(n)]
    return f, edges


@given(random_graph())
@settings(max_examples=200, deadline=None)
def test_union_find_matches_gudhi(g):                          # test 6
    check(*g)


@given(random_graph(ties=True))
@settings(max_examples=200, deadline=None)
def test_union_find_matches_gudhi_with_ties(g):                # test 6: ties
    check(*g)


def test_isolated_vertices_and_disconnected_graph():           # test 6: edge cases
    res = check([3.0, 1.0, 2.0, 5.0], [(0, 1)])                # components {0,1}, {2}, {3}
    assert sorted(res.essential.peak.astype(int)) == [0, 2, 3] and len(res.pairs) == 0
    check([1.0], [])
    check([2.0, 2.0, 2.0], [(0, 1), (1, 2), (0, 2)])


def test_three_components_meet_at_one_vertex():
    # star: centre 0 is low, leaves 1, 2, 3 are peaks 5 > 4 > 3. Both lower peaks die at the centre; parent is the eldest.
    res = check([0.0, 5.0, 4.0, 3.0], [(0, 1), (0, 2), (0, 3)])
    assert mt.tree_signature(res) == frozenset({(2, 1), (3, 1)})
    res2 = check([0.0, 5.0, 4.0, 3.0], [(0, 3), (0, 2), (0, 1)])    # neighbour order must not matter
    assert mt.tree_signature(res2) == mt.tree_signature(res)


def test_same_diagram_different_merge_trees():                 # test 5, the tree half (§3.3 example)
    # Map 1: A(10) - x(4) - B(8) - y(5) - C(6): C merges into B at 5, then B into A at 4.
    # Map 2: B(8) - x(4) - A(10) - y(5) - C(6): C merges into A at 5, and B merges into A at 4.
    e = [(0, 1), (1, 2), (2, 3), (3, 4)]
    r1 = check([10.0, 4.0, 8.0, 5.0, 6.0], e)
    r2 = check([8.0, 4.0, 10.0, 5.0, 6.0], e)
    d = lambda r: sorted(zip(r.pairs.birth, r.pairs.death))
    assert d(r1) == d(r2) == [(6.0, 5.0), (8.0, 4.0)]          # identical H0 diagrams
    assert mt.tree_signature(r1) == frozenset({(4, 2), (2, 0)})     # C -> B -> A   (hub and spoke through B)
    assert mt.tree_signature(r2) == frozenset({(4, 2), (0, 2)})     # C -> A, B -> A (independent hotspots)
    assert mt.tree_signature(r1) != mt.tree_signature(r2)
