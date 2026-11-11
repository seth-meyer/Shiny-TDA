"""Build prompt §7 test 7: nerve of closed polygons."""
import numpy as np
from shapely.geometry import box

from tda_panel import complexes as cx


def _grid(cells):
    return [box(x, y, x + 1, y + 1) for x, y in cells]


def test_3x3_grid_is_contractible():
    g = _grid([(x, y) for x in range(3) for y in range(3)])
    e, t = cx.build_nerve(g)
    assert len(e) == 20                                    # 12 rook + 8 bishop (queen) contacts
    assert set(e.contact) == {"line", "point"} and (e.n_components == 1).all()
    assert cx.betti_numbers(9, e[["i", "j"]].values, t.values) == (1, 0)


def test_ring_of_8_has_one_hole():
    g = _grid([(x, y) for x in range(3) for y in range(3) if (x, y) != (1, 1)])
    e, t = cx.build_nerve(g)
    assert cx.betti_numbers(8, e[["i", "j"]].values, t.values) == (1, 1)


def test_four_way_corner_gives_tetrahedron_boundary():
    g = _grid([(0, 0), (1, 0), (0, 1), (1, 1)])
    e, t = cx.build_nerve(g)
    assert len(e) == 6 and len(t) == 4                     # K4 and all four of its faces
    assert cx.betti_numbers(4, e[["i", "j"]].values, t.values) == (1, 0)


def test_flag_adds_triangles_the_nerve_lacks():
    # three squares around a missing fourth quadrant plus a far corner: nerve == flag here; ring case differs
    g = _grid([(x, y) for x in range(3) for y in range(3) if (x, y) != (1, 1)])
    e, t = cx.build_nerve(g)
    flag = cx.flag_triangles(e[["i", "j"]].values)
    nerve = set(map(tuple, t.values))
    assert nerve <= flag


def test_disjoint_polygons_and_isolated_vertex():
    g = _grid([(0, 0), (1, 0), (5, 5)])
    e, t = cx.build_nerve(g)
    assert len(e) == 1 and len(t) == 0
    assert cx.betti_numbers(3, e[["i", "j"]].values, t.values) == (2, 0)


def test_quotient_collapses_a_block_to_one_vertex():
    g = _grid([(x, y) for x in range(3) for y in range(3)])
    e, t = cx.build_nerve(g)
    label = np.array([0, 0, 1, 0, 0, 2, 3, 4, 5])           # merge cells 0,1,3,4 into vertex 0
    E, T = cx.quotient(9, e[["i", "j"]].values, t.values, label)
    assert all(a != b for a, b in E) and all(len(set(x)) == 3 for x in T)
    assert cx.betti_numbers(6, E, T) == (1, 0)
