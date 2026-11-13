"""Watershed basins (DECISIONS G4-b)."""
import numpy as np
import pandas as pd
import pytest

from tda_panel import basins as bs
from tda_panel import config as config_mod


def test_watershed_on_a_path():
    # 0 - 1 - 2 - 3 - 4 with f = 5, 1, 3, 2, 4: peaks 0, 2, 4.
    nb = bs.neighbour_lists(5, np.array([[0, 1], [1, 2], [2, 3], [3, 4]]))
    peak = bs.watershed(np.array([5.0, 1.0, 3.0, 2.0, 4.0]), nb)
    assert peak.tolist() == [0, 0, 2, 4, 4]                    # vertex 1 climbs to 0 (5 > 3); vertex 3 climbs to 4 (4 > 3)


def test_watershed_ties_and_isolated_vertices():
    nb = bs.neighbour_lists(4, np.array([[0, 1], [1, 2]]))     # vertex 3 is isolated
    peak = bs.watershed(np.array([2.0, 2.0, 2.0, 0.0]), nb)
    assert peak.tolist() == [0, 0, 0, 3]                       # flat: the lowest index is the peak; an isolated vertex is its own basin


def test_basins_partition_and_peaks_are_local_maxima():
    rng = np.random.default_rng(3)
    n = 60
    edges = np.array([(i, j) for i in range(n) for j in range(i + 1, n) if rng.random() < 0.08])
    f = rng.normal(size=n)
    nb = bs.neighbour_lists(n, edges)
    peak = bs.watershed(f, nb)
    assert (peak[peak] == peak).all()                          # every basin contains its own peak
    for p in set(peak.tolist()):
        assert all(f[y] < f[p] for y in nb[p])                 # a peak has no higher neighbour
    assert all(f[peak[v]] >= f[v] for v in range(n))


@pytest.mark.parametrize("geo", ["national_conus", "state_06"])
def test_basin_peaks_equal_h0_classes_of_the_stored_diagrams(geo):
    cfg = config_mod.load()
    a = cfg.data / "derived" / "basins" / f"basin_assignment_{geo}_eb_global.parquet"
    if not a.exists():
        pytest.skip("run `tda-panel basins` first")
    A, B = pd.read_parquet(a), pd.read_parquet(cfg.data / "derived" / "basins" / f"basin_table_{geo}_eb_global.parquet")
    assert set(map(tuple, A[["window", "year"]].drop_duplicates().values)) == {(3, 2014), (2, 2017), (2, 2019), (3, 2024)}
    for (w, y), g in A.groupby(["window", "year"]):
        dg = pd.read_parquet(cfg.data / "derived" / "diagrams" / f"diagrams_{geo}_eb_global_w{w}.parquet")
        dg = dg[(dg.indicator == "hiv_diagnoses") & (dg.year == y) & (dg.dim == 0)]
        assert set(g[g.is_peak].fips) == set(dg.birth_fips)    # watershed peaks == GUDHI's H0 classes (incl. the essential one)
        b = B[(B.window == w) & (B.year == y)]
        assert b.counties.sum() == len(g) and np.isclose(b.pop13.sum(), g.pop13.sum())
        assert ((b.share_pop_ehe_any >= 0) & (b.share_pop_ehe_any <= 1 + 1e-9)).all()
        assert (b.rate_lo_per100k <= b.rate_hi_per100k + 1e-12).all() and (b.relief >= 0).all()
