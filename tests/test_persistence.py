"""Build prompt §7 tests 1–5, 7 (GUDHI cross-check) and 8. Needs GUDHI (not installable on Linux aarch64)."""
import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st
from scipy.spatial import Delaunay

gudhi = pytest.importorskip("gudhi")

from tda_panel import complexes as cx
from tda_panel import filtrations as fl
from tda_panel import persistence as ps


def delaunay(seed: int, n: int):
    """Random planar triangulation: a contractible 2-complex with n vertices."""
    pts = np.random.default_rng(seed).random((n, 2))
    tri = np.sort(Delaunay(pts).simplices, axis=1)
    edges = np.unique(np.vstack([tri[:, [0, 1]], tri[:, [0, 2]], tri[:, [1, 2]]]), axis=0)
    return edges, tri


def finite(p, dim):
    q = p[(p.dim == dim) & ~p.essential]
    return q.sort_values(["birth_simplex", "death_simplex"], key=lambda s: s.map(tuple)).reset_index(drop=True)


graphs = st.tuples(st.integers(0, 10_000), st.integers(8, 60))


# ---------------------------------------------------------------- test 1
def test_to_superlevel_round_trip():
    f = np.array([3.0, -1.5, 0.0, 7.25])
    g = fl.sublevel_function(f)
    b, d = fl.to_superlevel(g, g)
    assert (b == f).all() and (d == f).all()
    b, d = fl.to_superlevel(-5.0, -2.0)                        # sublevel class of g born at -5, dies at -2
    assert (b, d) == (5.0, 2.0) and b - d >= 0


@given(graphs)
@settings(max_examples=40, deadline=None)
def test_stored_persistence_is_nonnegative_and_birth_ge_death(gr):
    edges, tri = delaunay(*gr)
    f = np.random.default_rng(gr[0] + 1).normal(size=gr[1])
    p = ps.lower_star_pairs(f, edges, tri)
    q = p[~p.essential]
    assert (q.persistence >= 0).all() and (q.birth >= q.death).all()
    ess = p[p.essential]
    assert len(ess) == 1 and ess.dim.iloc[0] == 0             # contractible: one essential H0, no essential H1
    assert ess.birth.iloc[0] == f.max() and ess.death.iloc[0] == -np.inf


# ---------------------------------------------------------------- test 2
@given(graphs, st.floats(-50, 50))
@settings(max_examples=40, deadline=None)
def test_shift_invariance(gr, c):
    edges, tri = delaunay(*gr)
    f = np.random.default_rng(gr[0] + 2).normal(size=gr[1])
    p, q = ps.lower_star_pairs(f, edges, tri), ps.lower_star_pairs(f + c, edges, tri)
    for dim in (0, 1):
        a, b = finite(p, dim), finite(q, dim)
        assert a.birth_simplex.tolist() == b.birth_simplex.tolist() and a.death_simplex.tolist() == b.death_simplex.tolist()
        assert np.allclose(b.birth, a.birth + c) and np.allclose(b.death, a.death + c)       # translated by (c, c)
        assert np.allclose(b.persistence, a.persistence, atol=1e-9)                          # persistence unchanged


def test_centering_removes_a_year_effect():
    edges, tri = delaunay(7, 40)
    f = np.random.default_rng(7).normal(size=40)
    c0, s0 = fl.center(f)
    c1, s1 = fl.center(f + 3.7)
    assert np.allclose(c0, c1) and s1 - s0 == pytest.approx(3.7)


# ---------------------------------------------------------------- test 3
@given(graphs)
@settings(max_examples=40, deadline=None)
def test_linear_response(gr):
    edges, tri = delaunay(*gr)
    f = np.round(np.random.default_rng(gr[0] + 3).normal(size=gr[1]), 3)
    f = f + np.arange(gr[1]) * 1e-5                            # distinct values
    p = ps.lower_star_pairs(f, edges, tri)
    h0 = p[(p.dim == 0) & ~p.essential]
    if h0.empty:
        return
    gap = np.diff(np.sort(f)).min()
    tau = 0.4 * gap                                            # below the minimum gap: no simplex is reordered
    row = h0.iloc[0]
    peak, col = row.birth_vertex, row.death_vertex
    f2 = f.copy()
    f2[peak] += tau                                            # perturb the peak, not its col
    p2 = ps.lower_star_pairs(f2, edges, tri)
    r2 = p2[(p2.dim == 0) & (p2.birth_vertex == peak)].iloc[0]
    assert r2.death_vertex == col                              # pairing unchanged
    assert r2.persistence == pytest.approx(row.persistence + tau, abs=1e-12)                 # prominence moves by exactly tau
    a = p[(p.dim == 0) & ~p.essential & (p.birth_vertex != peak)][["birth_vertex", "death_vertex", "persistence"]]
    b = p2[(p2.dim == 0) & ~p2.essential & (p2.birth_vertex != peak)][["birth_vertex", "death_vertex", "persistence"]]
    assert a.sort_values("birth_vertex").reset_index(drop=True).equals(b.sort_values("birth_vertex").reset_index(drop=True))


# ---------------------------------------------------------------- test 4
@given(graphs, st.floats(0.001, 2.0))
@settings(max_examples=40, deadline=None)
def test_stability(gr, scale):
    edges, tri = delaunay(*gr)
    rng = np.random.default_rng(gr[0] + 4)
    f = rng.normal(size=gr[1])
    h = rng.uniform(-scale, scale, size=gr[1])
    p, q = ps.lower_star_pairs(f, edges, tri), ps.lower_star_pairs(f + h, edges, tri)
    for dim in (0, 1):
        d1 = p[(p.dim == dim) & ~p.essential][["death", "birth"]].to_numpy()     # (lower, upper) coordinates
        d2 = q[(q.dim == dim) & ~q.essential][["death", "birth"]].to_numpy()
        assert gudhi.bottleneck_distance(d1, d2) <= np.abs(h).max() + 1e-7
    e1, e2 = p[p.essential].birth.iloc[0], q[q.essential].birth.iloc[0]
    assert abs(e1 - e2) <= np.abs(h).max() + 1e-12


# ---------------------------------------------------------------- test 5 (diagram half; tree half is in test_prominence.py)
MAP1 = (np.array([10.0, 4.0, 8.0, 5.0, 6.0]), np.array([[0, 1], [1, 2], [2, 3], [3, 4]]))   # A - x(4) - B - y(5) - C
MAP2 = (np.array([8.0, 4.0, 10.0, 5.0, 6.0]), np.array([[0, 1], [1, 2], [2, 3], [3, 4]]))   # B - x(4) - A - y(5) - C


def test_two_maps_share_one_h0_diagram():
    out = []
    for f, e in (MAP1, MAP2):
        p = ps.lower_star_pairs(f, e, np.empty((0, 3), dtype=int))
        out.append(sorted(zip(p[~p.essential].birth, p[~p.essential].death)))
        assert p[p.essential].birth.tolist() == [10.0]
    assert out[0] == out[1] == [(6.0, 5.0), (8.0, 4.0)]        # {C: (6, 5), B: (8, 4)} in both maps


# ---------------------------------------------------------------- test 7 (GUDHI vs the GF(2) reduction)
@given(graphs, st.integers(0, 6))
@settings(max_examples=30, deadline=None)
def test_betti_numbers_two_oracles_agree(gr, drop):
    edges, tri = delaunay(*gr)
    tri = tri[: max(len(tri) - drop, 0)]                       # removing triangles opens holes
    assert ps.betti_numbers_gudhi(gr[1], edges, tri) == cx.betti_numbers(gr[1], edges, tri)


# ---------------------------------------------------------------- test 8
def test_peak_and_col_fips_on_five_counties():
    # a path of five counties, west to east:  00001 - 00002 - 00003 - 00004 - 00005
    #   f:                                       5       1       3       2       4
    # Peaks: 00001 (5, global max), 00003 (3), 00005 (4).
    # Superlevel sweep: at 2 (county 00004) the components {00003} and {00005} meet -> the lower peak 00003 dies, col 00004.
    #                   at 1 (county 00002) {00001} meets {00003,00004,00005} (peak 4) -> peak 00005 dies, col 00002.
    verts = pd.DataFrame({"fips": ["00001", "00002", "00003", "00004", "00005"], "is_buffer": False})
    edges = pd.DataFrame({"i": [0, 1, 2, 3], "j": [1, 2, 3, 4]})
    tri = pd.DataFrame({"i": [], "j": [], "k": [], "in_nerve": [], "in_flag": []}).astype({"i": int, "j": int, "k": int, "in_nerve": bool, "in_flag": bool})
    f = np.array([5.0, 1.0, 3.0, 2.0, 4.0])
    status = np.array(["positive", "zero", "suppressed", "zero", "positive"])
    d = ps.diagram_table(f, verts, edges, tri, status).set_index("class_id")
    assert set(d.index) == {"H0:00001", "H0:00003", "H0:00005"}
    assert d.loc["H0:00003", ["birth", "death", "persistence", "death_fips"]].tolist() == [3.0, 2.0, 1.0, "00004"]
    assert d.loc["H0:00005", ["birth", "death", "persistence", "death_fips"]].tolist() == [4.0, 1.0, 3.0, "00002"]
    assert d.loc["H0:00001", "essential"] and d.loc["H0:00001", "death"] == -np.inf and pd.isna(d.loc["H0:00001", "death_fips"])
    assert d.loc["H0:00003", "death_simplex"] == ["00003", "00004"] or d.loc["H0:00003", "death_simplex"] == ["00004", "00005"]
    assert d.loc["H0:00003", "birth_status"] == "suppressed" and d.loc["H0:00003", "death_status"] == "zero"
    assert d.f_median.iloc[0] == 3.0


def test_ties_are_broken_by_vertex_order_and_kept_as_zero_persistence():
    # two equal peaks joined through a lower vertex: the lower index is the elder; and a flat edge gives a zero-persistence pair
    f = np.array([2.0, 1.0, 2.0])
    p = ps.lower_star_pairs(f, np.array([[0, 1], [1, 2]]), np.empty((0, 3), dtype=int))
    assert p[p.essential].birth_vertex.tolist() == [0]         # vertex 0 survives
    q = p[~p.essential]
    assert q.birth_vertex.tolist() == [2] and q.death_vertex.tolist() == [1] and q.persistence.tolist() == [1.0]
    f = np.array([1.0, 1.0, 0.0])                              # 0 and 1 tie and are adjacent
    p = ps.lower_star_pairs(f, np.array([[0, 1], [1, 2]]), np.empty((0, 3), dtype=int))
    assert (p.persistence >= 0).all() and p[p.essential].birth_vertex.tolist() == [0]


def test_h1_pit_birth_and_death_vertices():
    # ring of 8 high squares around a low centre: the pit is born when the ring closes, dies when the centre fills
    from shapely.geometry import box
    cells = [(x, y) for x in range(3) for y in range(3)]
    e, t = cx.build_nerve([box(x, y, x + 1, y + 1) for x, y in cells], with_diagnostics=False)
    f = np.array([5.0, 6.0, 7.0, 8.0, 0.0, 9.0, 10.0, 11.0, 12.0])    # centre (index 4) is the pit, f = 0
    p = ps.lower_star_pairs(f, e[["i", "j"]].to_numpy(), t.to_numpy())
    h1 = p[(p.dim == 1) & (p.persistence > 0)]
    assert len(h1) == 1 and not h1.essential.iloc[0]
    assert h1.death.iloc[0] == 0.0 and h1.death_vertex.iloc[0] == 4          # filled when the centre enters
    # The ring closes at f = 6, not 5: squares 1 = (0,1) and 3 = (1,0) touch at the corner point (1,1), so the seven
    # squares with f >= 6 already enclose the centre. The corner square (f = 5) is not needed to close the loop.
    assert h1.birth.iloc[0] == 6.0 and h1.birth_vertex.iloc[0] == 1


@pytest.mark.parametrize("geo", ["national_conus", "state_06"])
def test_real_complex_gudhi_agrees_with_gf2_and_has_one_component(geo):
    from tda_panel import config as config_mod
    d = config_mod.load().data / "derived" / "geo" / geo
    if not (d / "vertices.parquet").exists():
        pytest.skip("run `tda-panel build-geo` first")
    v, e, t = (pd.read_parquet(d / f"{k}.parquet") for k in ("vertices", "edges", "triangles"))
    E, T = e[["i", "j"]].to_numpy(), t[t.in_nerve][["i", "j", "k"]].to_numpy()
    assert ps.betti_numbers_gudhi(len(v), E, T) == cx.betti_numbers(len(v), E, T) == (1, 0)
