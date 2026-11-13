"""Phase 5 vineyards: the matching step on hand-built diagrams, then invariants of the stored tables.

# R: the matching is clue::solve_LSAP(); the invariants are dplyr::anti_join() checks against the diagram table.
"""
import numpy as np
import pandas as pd
import pytest

from tda_panel import vineyards as vy


def classes(rows):
    """rows: (peak, col, parent, birth_c, death_c). Essential when col is None."""
    d = pd.DataFrame(rows, columns=["peak_fips", "col_fips", "parent_peak_fips", "birth_c", "death_c"])
    d["class_id"] = "H0:" + d.peak_fips
    d["essential"] = d.col_fips.isna()
    d["ehe_county"] = False
    d["birth"], d["death"], d["persistence"] = d.birth_c, d.death_c, d.birth_c - d.death_c
    return d


LINE = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4, "F": 5, "G": 6}                         # counties on a line: hops = |i - j|


def hop_fn(f):
    return {g: abs(LINE[f] - LINE[g]) for g in LINE if abs(LINE[f] - LINE[g]) <= vy.MAX_HOPS}


def run(prev, cur):
    first, vine_of = vy.step(None, prev, {}, 2000, hop_fn)
    rows, vine_of2 = vy.step(prev, cur, vine_of, 2001, hop_fn)
    return first, rows.set_index("class_id"), vine_of2


def test_first_year_has_no_events():
    first, _, _ = run(classes([("A", None, None, 3.0, -np.inf), ("C", "B", "A", 2.0, 1.0)]), classes([("A", None, None, 3.0, -np.inf)]))
    assert first.event.tolist() == ["none", "none"] and first.vine_id.tolist() == ["H0:A@2000", "H0:C@2000"]


def test_identity_col_switch_and_parent_switch():
    prev = classes([("A", None, None, 3.0, -np.inf), ("C", "B", "A", 2.0, 1.0), ("E", "D", "C", 1.5, 0.5), ("G", "F", "E", 1.2, 0.2)])
    cur = classes([("A", None, None, 3.1, -np.inf), ("C", "B", "A", 2.2, 1.0), ("E", "F", "C", 1.5, 0.4), ("G", "F", "A", 1.2, 0.2)])
    _, r, vine_of = run(prev, cur)
    assert r.event.to_dict() == {"H0:A": "none", "H0:C": "none", "H0:E": "col_switch", "H0:G": "parent_switch"}
    assert (r.matched_by == "identity").all() and vine_of["H0:E"] == "H0:E@2000"
    assert bool(r.col_changed["H0:E"]) and not bool(r.col_changed["H0:G"]) and bool(r.parent_changed["H0:G"])
    assert not r.col_changed["H0:A"] and not r.parent_changed["H0:A"]                   # essential: None == None is "unchanged"


def test_peak_shift_keeps_the_vine_and_far_peaks_do_not_match():
    prev = classes([("A", None, None, 3.0, -np.inf), ("C", "B", "A", 2.0, 1.0)])
    near = classes([("A", None, None, 3.0, -np.inf), ("D", "B", "A", 2.05, 1.0)])       # the maximum moved one county over
    _, r, vine_of = run(prev, near)
    assert r.event["H0:D"] == "peak_shift" and r.matched_by["H0:D"] == "wasserstein" and r.peak_hops["H0:D"] == 1
    assert vine_of["H0:D"] == "H0:C@2000" and "death" not in set(r.event)
    far = classes([("A", None, None, 3.0, -np.inf), ("G", "F", "A", 2.05, 1.0)])        # same values, four counties away
    _, r, vine_of = run(prev, far)
    assert r.event["H0:G"] == "birth" and vine_of["H0:G"] == "H0:G@2001"
    assert r.event["H0:C"] == "death" and not r.present["H0:C"] and r.vine_id["H0:C"] == "H0:C@2000"


def test_matching_prefers_the_diagonal_when_the_points_are_far_apart_in_value():
    prev = classes([("C", "B", "A", 2.0, 1.9)])                                         # persistence 0.1: diagonal costs 0.05
    cur = classes([("D", "B", "A", 5.0, 1.0)])                                          # 3.0 away in birth
    assert vy.match_leftovers(prev, cur, np.array([[1]])) == []
    cur = classes([("D", "B", "A", 2.01, 1.9)])
    assert vy.match_leftovers(prev, cur, np.array([[1]])) == [(0, 0)]
    assert vy.match_leftovers(prev, cur, np.array([[3]])) == []                         # too many hops
    two_prev = classes([("B", "A", "A", 2.0, 1.0), ("C", "A", "A", 3.0, 1.0)])
    two_cur = classes([("D", "A", "A", 3.02, 1.0), ("E", "A", "A", 2.01, 1.0)])
    assert sorted(vy.match_leftovers(two_prev, two_cur, np.ones((2, 2)))) == [(0, 1), (1, 0)]   # the cheaper of the two assignments


def test_hops():
    nb = vy.neighbour_lists(5, np.array([[0, 1], [1, 2], [2, 3], [3, 4]]))
    assert vy.hops_from(0, nb, 2) == {0: 0, 1: 1, 2: 2}


@pytest.fixture(scope="module")
def stored():
    from tda_panel import config as cfg_mod
    cfg = cfg_mod.load()
    f = cfg.data / "derived" / "vineyards" / "vineyards_state_06_eb_global_w1.parquet"
    if not f.exists():
        pytest.skip("run `tda-panel vineyards` first")
    d = pd.read_parquet(cfg.data / "derived" / "diagrams" / "diagrams_state_06_eb_global_w1.parquet")
    return pd.read_parquet(f), d[(d.dim == 0) & ~d.zero_persistence & ~d.birth_is_buffer]


def test_stored_vineyard_is_the_diagram_table_plus_links(stored):
    v, d = stored
    p = v[v.present]
    key = ["indicator", "year", "class_id"]
    m = p.merge(d[key + ["birth", "death", "persistence"]], on=key, suffixes=("", "_d"), validate="one_to_one")
    assert len(m) == len(p) == len(d)                                                   # every class-year once, none invented
    assert np.array_equal(m.persistence, m.persistence_d) and np.array_equal(m.birth, m.birth_d)
    assert (p.persistence >= 0).all() and (p.birth >= p.death).all()
    assert np.allclose((p.birth_c - p.death_c)[~p.essential], p.persistence[~p.essential])   # centering never changes persistence
    assert set(v.event) <= set(vy.EVENTS) and not p.duplicated(["indicator", "year", "vine_id"]).any()


def test_stored_vineyard_events_are_consistent(stored):
    v, _ = stored
    p = v[v.present]
    first = p.groupby("indicator").year.transform("min")
    assert (p.event[p.year == first] == "none").all() and p.matched_by[p.year == first].isna().all()
    later = p[p.year > first]
    assert (later.matched_by.isna() == (later.event == "birth")).all()
    assert (later.event[later.matched_by == "wasserstein"] == "peak_shift").all()
    assert (later.peak_hops[later.matched_by == "wasserstein"].between(1, vy.MAX_HOPS)).all()
    ident = later[later.matched_by == "identity"]
    assert (ident.event == np.where(ident.col_changed, "col_switch", np.where(ident.parent_changed, "parent_switch", "none"))).all()
    dead = v[~v.present]
    assert (dead.event == "death").all() and dead.persistence.isna().all()
    for (ind, vine), g in v.groupby(["indicator", "vine_id"]):                          # a vine is one unbroken run of years
        yrs = g.year.to_numpy()
        assert np.array_equal(yrs, np.arange(yrs[0], yrs[0] + len(yrs))) and (~g.present).sum() <= 1
        assert g.present.iloc[:-1].all() and vine.endswith(f"@{yrs[0]}")
    births = int((later.event == "birth").sum())
    assert v.groupby("indicator").vine_id.nunique().sum() == births + int((p.year == first).sum())
