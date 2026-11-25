"""Phase 6 core slice: pure figure builders (synthetic data), display filters, and the app's artifacts-backed store.
No Shiny session is needed anywhere here; the click-through itself is checked in a browser (docs/PROGRESS.md).

# R: testthat with small tibbles built by hand; vdiffr is not needed because we assert on trace data, not pixels.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import plots  # noqa: E402
import state  # noqa: E402


# ---- synthetic fixtures ----------------------------------------------------------------------------------------------
def square(x0, y0):
    return [[[x0, y0], [x0 + 1, y0], [x0 + 1, y0 + 1], [x0, y0 + 1], [x0, y0]]]


FIPS = ["01001", "01003", "01005", "01007"]
GJ = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "id": f, "properties": {"fips": f}, "geometry": {"type": "Polygon", "coordinates": square(-90 + i, 30)}}
    for i, f in enumerate(FIPS)]}
NAMES = {f: f"County {i}, AL" for i, f in enumerate(FIPS)}


def surface():
    return pd.DataFrame({"fips": FIPS, "f": [1.0, 3.0, 2.0, 0.5], "rate_per100k": np.exp([1.0, 3.0, 2.0, 0.5]), "cases_lo": [1, 20, 6, 0],
                         "cases_hi": [4, 20, 6, 0], "pop13": [1e4, 2e5, 6e4, 3e3], "expected_count": [1.0, 20.0, 6.0, 0.3], "sd_f": [1.0, 0.2, 0.4, 1.8],
                         "obs_status": ["suppressed", "positive", "positive", "zero"], "censored": [True, False, False, False],
                         "imputed": [False] * 4, "is_buffer": [False, False, False, True], "is_supervertex": [False] * 4,
                         "ehe_county": [False, True, False, False], "ehe_rural_state": [True] * 4})


def classes():
    """Superlevel storage: birth >= death. One essential class, two finite ones."""
    c = pd.DataFrame({"class_id": ["H0:01003", "H0:01005", "H0:01001"], "dim": 0, "birth": [3.0, 2.0, 1.0], "death": [-np.inf, 1.5, 0.9],
                      "essential": [True, False, False], "f_median": 1.5, "peak_fips": ["01003", "01005", "01001"],
                      "peak": ["County 1, AL", "County 2, AL", "County 0, AL"], "col_fips": [None, "01001", "01007"],
                      "col": [None, "County 0, AL", "County 3, AL"], "birth_simplex": [["01003"], ["01005"], ["01001"]],
                      "death_simplex": [[], ["01001", "01005"], ["01001", "01007"]], "peak_rate_per100k": np.exp([3.0, 2.0, 1.0]),
                      "peak_pop13": [2e5, 6e4, 1e4], "peak_expected": [20.0, 6.0, 1.0], "peak_cases_lo": [20, 6, 1], "peak_cases_hi": [20, 6, 4],
                      "peak_status": ["positive", "positive", "suppressed"], "col_status": [None, "suppressed", "zero"], "z": [np.inf, 0.4, 0.05],
                      "ehe_county": [True, False, False], "ehe_rural_state": [True, True, True]})
    c["persistence"] = c.birth - c.death
    c["birth_c"], c["death_c"] = c.birth - c.f_median, c.death - c.f_median
    return c


# ---- display filters (G4-a) ------------------------------------------------------------------------------------------
def test_peak_rules_hide_rows_and_never_touch_values():
    c = classes()
    assert len(state.filter_classes(c, "none")) == 3
    assert state.filter_classes(c, "pop13_ge_50000").class_id.tolist() == ["H0:01003", "H0:01005"]
    assert state.filter_classes(c, "expected_ge_5").class_id.tolist() == ["H0:01003", "H0:01005"]
    assert state.filter_classes(c, "pop13_ge_20000", 0.6).class_id.tolist() == ["H0:01003"]        # essential always passes a threshold
    out = state.filter_classes(c, "none")
    pd.testing.assert_series_equal(out.persistence, c.persistence, check_names=False)                # ranks added, values untouched
    assert out["rank"].tolist() == [1, 2, 3] and "z" in out
    with pytest.raises(ValueError):
        state.rule_mask(c, "z_ge_2")                                                                 # z is never a filter


def test_selection_helpers():
    c = state.filter_classes(classes())
    assert state.class_at_peak(c, "01005") == "H0:01005" and state.class_at_peak(c, "01007") is None
    assert state.highlight_fips(c.iloc[0]) == (["01003"], [])                                        # essential: no col
    assert state.highlight_fips(c.iloc[1]) == (["01005"], ["01001"])                                 # solid = peak, dashed = col
    t = state.class_table(c)
    assert len(t) == len(c) and t.Prominence.iloc[0] == "∞" and t.z.iloc[0] == "—" and t["Col"].iloc[0] == "—"
    assert state.window_label(1, 2019) == "2019" and state.window_label(3, 2014) == "2012–2014"


def test_map_colouring_separates_neighbours():
    labels = np.array(["a", "a", "b", "c", "c", "d"])
    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0], [1, 4]])
    col = state.map_colouring(labels, edges)
    assert all(col[labels[i]] != col[labels[j]] for i, j in edges if labels[i] != labels[j])


# ---- map builders ----------------------------------------------------------------------------------------------------
def test_base_map_layout_and_restyle_payloads():
    fig = plots.base_map(GJ, FIPS, NAMES)
    assert len(fig.data) == 7 and fig.data[plots.T_FILL].type == "choroplethmap" and fig.layout.map.style == "white-bg"
    assert not fig.data[plots.T_STATE].lon and not fig.data[plots.T_STATE].showlegend and not fig.layout.map.layers  # no state, no border
    assert sum(t.geojson is not None for t in fig.data if hasattr(t, "geojson")) == 1               # the GeoJSON is sent once
    box = plots.view_box(GJ)
    assert box["center"]["lon"] == pytest.approx(-88.0) and 30 < box["center"]["lat"] < 31
    assert plots.geo_bounds(GJ) == (-90.0, -86.0, 30.0, 31.0)
    assert fig.layout.meta["tda_map"]["fit"] == [-90.0, -86.0, 30.0, 31.0]                         # the box the browser limits use (P6-n)

    s = surface()
    p = plots.surface_payload(s, centered=True, f_median=1.5)
    assert p["z"] == pytest.approx([-0.5, 1.5, 0.5, -1.0]) and p["zmin"] == -p["zmax"]             # centered: symmetric about 0
    p0 = plots.surface_payload(s, centered=False)
    assert p0["z"] == pytest.approx(s.f.tolist()) and p0["zmin"] < p0["zmax"]
    assert "interval-censored" in p["customdata"][0][6] and "buffer" in p["customdata"][3][6] and "EHE county" in p["customdata"][1][6]
    assert p["customdata"][0][2] == "1–4" and p["customdata"][1][2] == "20"

    st = plots.status_payload(s)
    assert st["z"] == [2.0, 0.0, 0.0, 1.0] and st["colorbar"]["ticktext"][2].startswith("suppressed")
    for props in (p, p0, st, plots.blank_payload(4)):                                                # every payload applies to trace 0
        fig.data[plots.T_FILL].update(props)
        assert len(fig.data[plots.T_FILL].z) == 4


def test_view_box_is_the_one_to_one_view():
    """1:1 = the zoom at which the box exactly fills the binding side of the window, less FIT_PAD (P6-n). Checked against
    the definition, not against the formula: at zoom z the world is 512 * 2**z px wide, so the box spans that share of it."""
    merc = lambda p: np.log(np.tan(np.pi / 4 + np.radians(p) / 2))
    for gj in (GJ, {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"fips": "x"},
                                                                "geometry": {"type": "Polygon", "coordinates": square(-72, 41)}}]}):
        x0, x1, y0, y1 = plots.geo_bounds(gj)
        for w, h in ((620, 520), (300, 900), (1400, 400)):
            z = plots.view_box(gj, width_px=w, height_px=h)["zoom"] + plots.FIT_PAD
            px_w = 512 * 2 ** z * (x1 - x0) / 360                        # box width in pixels at zoom z
            px_h = 512 * 2 ** z * (merc(y1) - merc(y0)) / (2 * np.pi)    # box height in pixels (Mercator y is in radians)
            assert max(px_w / w, px_h / h) == pytest.approx(1.0)          # fills one side exactly, fits inside the other


def test_map_limits_script():
    """The browser script carries the decided constants (3x in, 1:1 out, quarter-window pan margin) and goes in the page head."""
    import map_limits
    from shiny import ui
    js = map_limits.JS
    assert "__" + "MAX_ZOOM_IN__" not in js and "__PAN_MARGIN__" not in js and "__FIT_PAD__" not in js      # every placeholder filled
    assert "Math.log2(3.0)" in js and "PAN_MARGIN = 0.25;" in js and f"FIT_PAD = {plots.FIT_PAD!r};" in js
    for call in ("setMinZoom(lim.zFit)", "setMaxZoom(lim.zFit + MAX_ZOOM_IN)", "setMaxBounds(lim.bounds)", "meta.tda_map"):
        assert call in js
    dep = ui.TagList(map_limits.head()).render()["dependencies"][0]
    assert "__tdaMapLimits" in str(dep.head)
    src = (Path(__file__).resolve().parents[1] / "app" / "tda-app.py").read_text()
    assert "map_limits.head()" in src                                                               # the app puts it on the page


def test_outlines_and_dashes():
    rings = {f: [([c[0] for c in sq[0]], [c[1] for c in sq[0]])] for f, sq in ((f, square(-90 + i, 30)) for i, f in enumerate(FIPS))}
    lon, lat = plots.outline_xy(rings, ["01001", "01005"])
    assert lon.count(None) == 2 and len(lon) == len(lat) == 12
    ulon, _ = plots.union_outline(rings, ["01001", "01003"])                                        # two unit squares -> one 2 x 1 rectangle
    assert ulon.count(None) == 1 and min(v for v in ulon if v is not None) == -90 and max(v for v in ulon if v is not None) == -88
    dlon, dlat = plots.dashed_xy(plots.outline_xy(rings, ["01001"]), dashes_per_ring=8)
    assert dlon.count(None) == 8
    x, y = np.array([np.nan if v is None else v for v in dlon]), np.array([np.nan if v is None else v for v in dlat])
    drawn = np.nansum(np.hypot(np.diff(x), np.diff(y)))
    assert drawn == pytest.approx(2.0, abs=1e-9)                                                     # half of the perimeter (4) is drawn
    assert plots.dashed_xy(([], [])) == ([], [])
    pts = plots.points_payload(["01003"], {"01003": (-88.5, 30.5)}, ["x"], ["H0:01003"])
    assert pts["lon"] == [-88.5] and pts["customdata"] == ["H0:01003"]


def test_basin_payload_hides_basins_without_reassigning():
    assign = pd.DataFrame({"fips": FIPS, "basin_peak_fips": ["01003", "01003", "01005", "01005"], "f": [1.0, 3.0, 2.0, 0.5],
                           "f_gap_to_peak": [2.0, 0.0, 0.0, 1.5], "obs_status": ["suppressed", "positive", "positive", "zero"], "colour": [0, 0, 1, 1]})
    table = pd.DataFrame({"basin_peak_fips": ["01003", "01005"], "peak_name": ["County 1, AL", "County 2, AL"], "counties": [2, 2],
                          "share_pop_ehe_county": [0.95, 0.0], "share_pop_ehe_any": [1.0, 1.0], "peak_f": [3.0, 2.0]})
    p = plots.basin_payload(assign, table, "basin", shown={"01003"})
    assert p["z"] == [0.0, 0.0, None, None]                                                          # hidden basin is blank, not merged
    p = plots.basin_payload(assign, table, "share_pop_ehe_county")
    assert p["z"] == pytest.approx([0.95, 0.95, 0.0, 0.0]) and (p["zmin"], p["zmax"]) == (0.0, 1.0)
    with pytest.raises(ValueError):
        plots.basin_payload(assign, table, "nonsense")


# ---- diagram ---------------------------------------------------------------------------------------------------------
def test_diagram_coordinates_keep_the_superlevel_convention():
    c = state.filter_classes(classes())
    x, y, ess = plots.diagram_xy(c, "lifetime", centered=True)
    fin = ~c.essential.to_numpy()
    assert (y[fin] >= 0).all() and y[fin] == pytest.approx(c.persistence[fin]) and x == pytest.approx(c.birth - 1.5)
    assert ess > y[fin].max() and y[~fin] == pytest.approx(ess)                                      # essential drawn above the rest
    x, y, ess = plots.diagram_xy(c, "birth_death", centered=False)
    assert (y[fin] <= x[fin]).all() and ess < y[fin].min()                                           # death <= birth: below the diagonal
    xc, yc, _ = plots.diagram_xy(c, "birth_death", centered=True)
    assert (x - y)[fin] == pytest.approx((xc - yc)[fin])                                             # centering never changes persistence
    with pytest.raises(ValueError):
        plots.diagram_xy(c, "death_birth", True)


def test_diagram_figure_traces_and_selection():
    c = state.filter_classes(classes())
    fig = plots.diagram_figure(c, "lifetime", True, "H0:01005")
    assert [t.name for t in fig.data] == ["other peaks", "EHE county peak", "selected"]
    assert sorted(list(fig.data[0].customdata) + list(fig.data[1].customdata)) == sorted(c.class_id)  # click target = class_id
    assert list(fig.data[2].x) == [0.5] and list(fig.data[2].y) == [0.5]
    assert plots.selected_xy(c, "lifetime", True, "H0:99999") == ([], [])
    for empty in (None, c.iloc[:0]):
        assert len(plots.diagram_figure(empty).data) == 3                                            # same trace layout when empty
    bd = plots.diagram_figure(c, "birth_death", False)
    assert any(s.type == "line" for s in bd.layout.shapes)                                           # the diagonal


def test_status_by_year():
    n = pd.DataFrame({"year": [2019, 2020], "positive": [3, 2], "zero": [1, 2], "suppressed": [5, 5], "not_available": [0, 0]})
    fig = plots.status_by_year(n, 2020)
    assert len(fig.data) == 4 and fig.layout.barmode == "stack" and sum(sum(t.y) for t in fig.data) == 18


# ---- the store, on the real artifacts (skipped where Data/derived is absent) ---------------------------------------------
@pytest.fixture(scope="module")
def store():
    try:
        s = state.Store()
    except Exception as e:                                                                           # no config / reference data here
        pytest.skip(f"no project data: {e}")
    if not s.geo_ids or not (s.derived / "diagrams").exists():
        pytest.skip("Data/derived not built")
    return s


@pytest.mark.parametrize("geo_id", ["national_conus", "state:06", "state:48", "state:11", "state:38"])
def test_store_tables_agree_with_each_other(store, geo_id):
    if geo_id not in store.geo_ids:
        pytest.skip(geo_id)
    g = store.geo(geo_id)
    assert set(g.fips) == {ft["properties"]["fips"] for ft in g.geojson["features"]} and set(g.lonlat) == set(g.fips)
    key = (geo_id, "eb_global", 1, 2019, "hiv_diagnoses")
    s = store.surface(*key)
    assert len(s) == len(g.fips) and s.fips.tolist() == g.fips and np.isfinite(s.f).all()
    for dim in (0, 1):
        c = store.classes(*key, dim)
        assert (c.persistence >= 0).all() and (c.birth >= c.death).all()                             # superlevel storage
        fin = ~c.essential
        assert np.allclose(c.birth_c[fin] - c.death_c[fin], c.persistence[fin])
        assert np.allclose(c.f_median, store.f_median(*key))                                         # map and diagram share one zero
    c0 = store.classes(*key, 0)
    assert np.allclose(c0.birth, s.set_index("fips").f[c0.peak_fips])                                # birth = f at the peak county
    assert int(c0.essential.sum()) == 1 and not s.set_index("fips").is_buffer[c0.peak_fips].any()
    assert (c0.z[~c0.essential] >= 0).all()
    assert store.surface(geo_id, "bym2", 1, 2019, "hiv_diagnoses") is None and store.classes(geo_id, "bym2", 3, 2014, "hiv_diagnoses", 0) is None
    n = store.noise_by_year(geo_id, "eb_global", 1, "hiv_diagnoses")
    assert (n[state.STATUSES].sum(axis=1) == n.units).all()


def test_store_basin_snapshots(store):
    g = store.geo("national_conus")
    assert len(store.snapshots) == 4
    for w, y in store.snapshots:
        a, t = store.basin_snapshot("national_conus", "eb_global", w, y)
        assert a.fips.tolist() == g.fips and set(a.basin_peak_fips) == set(t.basin_peak_fips)
        assert t.counties.sum() == len(a) and t.share_pop_ehe_county.between(0, 1).all()
        v = state.basin_view(t, "pop13_ge_50000")
        assert 0 < len(v) < len(t) and (v.peak_pop13 >= 50_000).all()
        assert len(plots.basin_payload(a, t, "basin", set(v.basin_peak_fips))["z"]) == len(g.fips)
    assert store.basin_snapshot("national_conus", "bym2", 3, 2014) is None


def test_clip_geo_synthetic():
    """A 2 x 2 grid of counties in two states, edges in a cycle: the clip keeps one state's vertices and the edge between them."""
    v = pd.DataFrame({"vertex_index": range(4), "fips": ["01001", "01003", "13001", "13003"], "state_fips": ["01", "01", "13", "13"],
                      "is_buffer": False, "name": ["a", "b", "c", "d"]})
    g = state.Geo("national_conus", v, {"type": "FeatureCollection", "features": [{"properties": {"fips": f}} for f in v.fips]}, v.fips.tolist(),
                  dict(zip(v.fips, v.name)), {f: (0.0, 0.0) for f in v.fips}, {f: [] for f in v.fips}, np.array([[0, 1], [1, 2], [2, 3], [3, 0]]))
    c = state.clip_geo(g, "13")
    assert c.geo_id == "national_conus@13" and c.fips == ["13001", "13003"] and c.verts.vertex_index.tolist() == [0, 1]
    assert c.edges.tolist() == [[0, 1]] and len(c.geojson["features"]) == 2 and c.names["01001"] == "a"      # names keep the parent's
    assert state.split_clip(c.geo_id) == ("national_conus", "13") and state.split_clip("state:06") == ("state:06", None)
    with pytest.raises(KeyError):
        state.clip_geo(g, "48")


def test_store_basins_by_state(store):
    """Every state in national_conus can be shown from the stored national basins, cut at the state line (P6-l)."""
    from modules import basins as mb
    bs = store.basin_states()
    nat = store.geo("national_conus")
    assert set(bs) == set(nat.verts.state_fips) | {g[6:] for g in store.geo_ids if g.startswith("state:")}
    assert "02" not in bs and "15" not in bs                                       # not in national_conus, no state geography built
    assert all(src["own"] == f"state:{st}" for st, src in bs.items())            # S-b, S-c: every contiguous state and DC is built
    assert mb.resolve(store, "06", "own") == "state:06" and mb.resolve(store, "06", "national") == "national_conus@06"
    assert mb.resolve(store, "", "own") is None and mb.resolve(store, mb.NATIONAL, "own") == "national_conus"
    w, y = store.snapshots[0]
    a0, t0 = store.basin_snapshot("national_conus", "eb_global", w, y)
    n_in_view = 0
    for st in bs:
        gid = state.clip_id(st)
        g = store.geo(gid)
        a, t = store.basin_snapshot(gid, "eb_global", w, y)
        assert a.fips.tolist() == g.fips and set(a.basin_peak_fips) == set(t.basin_peak_fips)
        assert t.counties_in_view.sum() == len(g.fips) and (t.counties_in_view <= t.counties).all()
        assert np.allclose(t.pop13_in_view.sum(), a.pop13.sum())
        assert (a.set_index("fips").basin_peak_fips == a0.set_index("fips").basin_peak_fips[g.fips]).all()   # nothing recomputed
        whole = t0.set_index("basin_peak_fips").loc[t.basin_peak_fips]                    # whole-basin columns are the national ones
        assert (whole.counties.to_numpy() == t.counties.to_numpy()).all() and np.allclose(whole.pop13, t.pop13)
        assert set(t.basin_peak_fips[t.peak_in_view]) == set(a.basin_peak_fips[a.is_peak])
        assert len(plots.basin_payload(a, t, "basin")["z"]) == len(g.fips)
        assert list(state.basin_table(state.basin_view(t))).index("Counties in state") == 2
        n_in_view += len(g.fips)
    assert n_in_view == len(nat.fips)                                              # the states partition the national map


def test_alaska_hawaii_out_and_states_with_buffer(store):
    """S-a: no AK / HI geography; S-b: every contiguous state + DC has state:XX with a buffer ring."""
    assert not any(g in store.geo_ids for g in ("state:02", "state:15"))
    for g in store.geo_ids:
        if g.startswith("state:"):
            assert store.cfg["geographies"][g]["buffer"] is True
    v = store.geo("state:11").verts
    assert v.fips[~v.is_buffer].tolist() == ["11001"] and v.is_buffer.sum() >= 1
    assert state.geo_label("state:11").startswith("DC: one county")


def test_empty_diagrams_load(store):
    """DC has one county and no loop: its H1 diagram is empty, and the app must still load it (empty frames lose dtypes)."""
    c = store.classes("state:11", "eb_global", 1, 2019, "hiv_diagnoses", 1)
    assert c is not None and c.empty and c.peak_pop13.dtype == float
    ct = store.classes("state:09", "eb_global", 1, 2019, "hiv_diagnoses", 0)                   # CT-a: real peaks now
    assert len(ct) >= 1 and ct.peak_fips.str.fullmatch(r"091\d0").all()                       # (it was empty every year)
    assert state.class_table(state.filter_classes(c)).empty


def test_stale_surfaces_are_hidden(store):
    """CT-a changed national_conus from 3,101 to 3,109 vertices; the BYM2 runs predate it and must not be offered."""
    o = store.options("national_conus")
    assert "bym2" not in o and ("national_conus", "bym2", 3) in store.stale
    assert "bym2" in store.options("state:06")                                         # California's BYM2 still matches


def test_prior_flag(store):
    """ND, 2012-2014, diagnoses: the global EB prior variance hit 0 (smoothing log, 2026-11-15)."""
    assert "hit its bound" in store.prior_flag("state:38", 3, 2014, "hiv_diagnoses")
    assert store.prior_flag("national_conus", 3, 2014, "hiv_diagnoses") is None
    assert store.prior_flag("national_conus@38", 3, 2014, "hiv_diagnoses") is None      # the clip uses the national prior


def test_app_never_imports_gudhi_or_streamlit():
    src = "".join(p.read_text() for p in (Path(__file__).resolve().parents[1] / "app").rglob("*.py"))
    for banned in ("import gudhi", "from gudhi", "import streamlit", "gtda"):
        assert banned not in src


def test_base_map_from_real_geography(store):
    from modules import _map
    g = store.geo("state:06")
    fig = _map.build(SimpleNamespace(store=store), g, "peaks")
    assert fig.data[plots.T_FILL].meta == "state:06" and len(fig.data[plots.T_FILL].locations) == len(g.fips)
    assert 3 < fig.layout.map.zoom < 8
    lon = [x for x in fig.data[plots.T_STATE].lon if x is not None]
    assert lon and fig.data[plots.T_STATE].line.width >= 3 and fig.data[plots.T_STATE].showlegend      # bold border, in the legend
    halo, line = fig.layout.map.layers                                                                  # drawn as layout layers, on top
    assert halo.below == "" == line.below and halo.line.width > line.line.width >= 3 and line.color == plots.STATE_LINE["color"]
    n_pieces = sum(x is None for x in fig.data[plots.T_STATE].lon)
    assert len(line.source["geometry"]["coordinates"]) == n_pieces
    v = g.verts
    assert min(lon) >= v.lon[~v.is_buffer].min() - 1.5 and max(lon) <= -114                          # California's border, not the buffer's
    assert state.state_border(store, "national_conus") == ([], [])


def test_state_border_every_state_view(store):
    """Every state view has a border; its pieces are few (a state is one polygon plus its islands), not one per county."""
    for gid in [g for g in store.geo_ids if g.startswith("state:")] + [state.clip_id("48")]:
        lon, _ = state.state_border(store, gid)
        pieces = sum(x is None for x in lon)
        assert lon and 1 <= pieces <= 25, (gid, pieces)


# ---- vineyard tab ----------------------------------------------------------------------------------------------------
def vines():
    """Two vines over 2000-2002: X (EHE peak, essential in 2001, col switch in 2002) and Y (born 2001, dies after 2001)."""
    rows = [("X@2000", "H0:X", 2000, True, "none", 1.0, False, True, False), ("X@2000", "H0:X", 2001, True, "none", np.inf, True, True, False),
            ("X@2000", "H0:X", 2002, True, "col_switch", 0.4, False, True, True), ("Y@2001", "H0:Y", 2001, True, "birth", 0.2, False, False, False),
            ("Y@2001", "H0:Y", 2002, False, "death", np.nan, False, False, False)]
    v = pd.DataFrame(rows, columns=["vine_id", "class_id", "year", "present", "event", "persistence", "essential", "ehe_county", "col_changed"])
    v["parent_changed"], v["peak"], v["col"], v["parent"] = False, v.class_id.str[3:] + " County", "C County", "P County"
    v["col_status"], v["peak_status"], v["matched_by"], v["peak_hops"] = "zero", "positive", None, np.nan
    v["peak_pop13"], v["peak_expected"] = np.where(v.vine_id == "X@2000", 9e5, 4e3), np.where(v.vine_id == "X@2000", 90.0, 0.4)
    return v


def test_vine_summary_and_picking():
    s = state.vine_summary(vines()).set_index("vine_id")
    assert s.years.to_dict() == {"X@2000": 3, "Y@2001": 1}                                           # the death row is not a year lived
    assert s.median_prominence["X@2000"] == pytest.approx(0.7) and s.max_prominence["X@2000"] == 1.0    # infinity left out of both
    assert s.col_switches["X@2000"] == 1 and bool(s.ever_essential["X@2000"])
    s = s.reset_index()
    assert state.pick_vines(s, "ehe", 10).vine_id.tolist() == ["X@2000"]
    assert state.pick_vines(s, "top", 10).vine_id.tolist() == ["X@2000", "Y@2001"] and len(state.pick_vines(s, "top", 1)) == 1
    assert state.pick_vines(s, "top", 10, "pop13_ge_50000").vine_id.tolist() == ["X@2000"]
    assert state.pick_vines(s, "top", 10, "none", 0.5).vine_id.tolist() == ["X@2000"]
    with pytest.raises(ValueError):
        state.pick_vines(s, "all", 10)
    t = state.vine_table(vines(), "Y@2001")
    assert t.Event.tolist() == ["birth", "death"] and t.Prominence.tolist() == ["0.200", "—"]
    assert state.vine_table(vines(), "X@2000").Prominence.tolist() == ["1.000", "∞", "0.400"]


def test_vineyard_figure():
    v = vines()
    fig = plots.vineyard_figure(v, "X@2000", year=2001, covid_years=[2001], window=1)
    assert len(fig.data) == 2 + len(plots.EVENT_STYLE) + 1
    other, ehe, sel = fig.data[0], fig.data[1], fig.data[-1]
    assert list(ehe.x) == [2000, 2001, 2002, None] and list(other.x) == [2001, None]               # death rows are not on a line
    ess = ehe.y[1]
    assert ess > 1.0 and list(ehe.y)[0] == 1.0 and list(ehe.y)[2] == 0.4                            # essential year drawn above the rest
    assert all(y is None or y >= 0 for t in fig.data for y in t.y)                                  # prominence is never negative
    by_name = {t.name: t for t in fig.data}
    assert list(by_name["col switched"].x) == [2002] and list(by_name["birth"].x) == [2001]
    death = by_name["death (year after the last)"]
    assert list(death.x) == [2002] and list(death.y) == [0.0] and list(death.customdata) == ["Y@2001"]
    assert list(sel.x) == [2000, 2001, 2002] and plots.vine_xy(fig, "nope") == ([], []) and plots.vine_xy(fig, None) == ([], [])
    assert len(fig.layout.shapes) >= 2                                                              # regime band and year line
    for empty in (None, v.iloc[:0]):
        assert len(plots.vineyard_figure(empty).data) == len(fig.data)


def test_store_vineyard(store):
    v = store.vineyard("state:06", "eb_global", 1, "hiv_diagnoses")
    if v is None:
        pytest.skip("run `tda-panel vineyards` first")
    assert v.peak.notna().all() and set(v.indicator) == {"hiv_diagnoses"}
    c = store.classes("state:06", "eb_global", 1, 2019, "hiv_diagnoses", 0)
    p = v[v.present & (v.year == 2019)]
    assert sorted(p.class_id) == sorted(c.class_id)                                                 # the tab and the diagram show the same classes
    assert store.vineyard("state:06", "bym2", 3, "hiv_diagnoses") is None
    s = state.vine_summary(v)
    assert len(plots.vineyard_figure(v[v.vine_id.isin(state.pick_vines(s, "ehe", 40).vine_id)]).data) == 8


# ---- event study tab -------------------------------------------------------------------------------------------------
def es_frames():
    rows = []
    for spec, label, shift in (("main", "main", 0.0), ("sup1", "suppressed = 1", 0.01), ("sup4", "suppressed = 4", -0.01), ("f_peak", "f(peak) only", 0.1)):
        for k in (-3, -2, 1, 2):
            b = -0.1 * (k > 0) + shift
            rows.append((spec, label, "prominence", 1, "national_conus", k, b, 0.05, 0.04, b - 0.1, b + 0.1, 100, 10, 3, 2020 + k, k > 0))
    coefs = pd.DataFrame(rows, columns=["spec", "label", "outcome", "window", "geo_id", "event_time", "estimate", "se", "p_value", "ci_lo", "ci_hi",
                                        "n_obs", "n_pairs", "n_treated_pairs", "year", "post"])
    tests = pd.DataFrame([(s, l, "prominence", t, st, p, 100, 10, 3, 2) for s, l in (("main", "main"), ("sup1", "suppressed = 1"), ("sup4", "suppressed = 4"))
                          for t, st, p in (("pre", 4.4, 0.0002), ("post", 0.9, 0.47))],
                         columns=["spec", "label", "outcome", "test", "stat", "p_value", "n_obs", "n_pairs", "n_treated_pairs", "n_treated_clusters"])
    return coefs, tests


def test_event_study_figure_and_table():
    coefs, tests = es_frames()
    fig = plots.event_study_figure(coefs, ["main", "sup1", "sup4"], ref_year=2019, start_year=2020, covid_years=[2020])
    assert [t.name for t in fig.data] == ["main", "suppressed = 1", "suppressed = 4", "reference year (2019) = 0"]
    main = fig.data[0]
    assert list(main.y) == pytest.approx([0.0, 0.0, -0.1, -0.1])                                   # estimates are plotted as given: no sign change
    assert [round(x) for x in main.x] == [2017, 2018, 2021, 2022] and 2020 not in [round(x) for x in main.x]   # event time -> year; 2020 absent
    assert list(main.error_y.array) == pytest.approx([0.1] * 4) and list(main.error_y.arrayminus) == pytest.approx([0.1] * 4)
    assert list(fig.data[-1].x) == [2019] and list(fig.data[-1].y) == [0.0]
    assert len({round(t.x[0], 3) for t in fig.data[:3]}) == 3                                       # the three series are dodged apart
    assert len(plots.event_study_figure(coefs, ["main", "nope"]).data) == 2                         # unknown specs are skipped
    assert len(plots.event_study_figure(None, ["main"]).data) == 0
    t = state.es_tests_table(tests, ["main", "sup1"])
    assert t["Pre-trend p"].tolist() == ["0.0002", "0.0002"] and t["Post p"].tolist() == ["0.4700", "0.4700"] and t["Treated pairs"].tolist() == [3, 3]
    assert set(sum((v[1] for v in state.ES_VIEWS.values()), [])) == {"main", "sup1", "sup4", "f_peak", "f_col", "colpub", "adjacent", "f_peak_2012", "prom_2012"}
    assert len(state.es_tests_table(tests, ["main", "f_peak_2012"])) == 1                           # runs missing from the file are skipped


def test_store_event_study(store):
    e = store.event_study("national_conus", 1)
    if e is None:
        pytest.skip("run Rscript r/event_study_fixed_pairs.R first")
    coefs, tests = e
    assert set(coefs.spec) >= {"main", "sup1", "sup4", "f_peak", "f_col"} and (coefs.year == coefs.event_time + 2020).all()
    assert not coefs.event_time.isin([-1, 0]).any()                                                 # reference year and dropped 2020
    assert (coefs.ci_lo <= coefs.estimate).all() and (coefs.estimate <= coefs.ci_hi).all()
    w = coefs.pivot(index="event_time", columns="spec", values="estimate")
    assert np.allclose(w.main, w.f_peak - w.f_col, atol=1e-9)                                       # prominence = f(peak) - f(col), coefficient by coefficient
    assert len(state.es_tests_table(tests, ["main", "f_peak", "f_col"])) == 3
    assert store.event_study("state:06", 1) is None


def test_event_study_wild_columns():
    _, tests = es_frames()
    wild = pd.DataFrame({"spec": ["main", "main", "main"], "test": ["pre", "post", "k=1"], "p_wild": [0.08, 0.59, 0.2]})
    assert state.es_wild_p(wild, "main", "pre") == 0.08 and np.isnan(state.es_wild_p(wild, "sup1", "pre")) and np.isnan(state.es_wild_p(None, "main", "pre"))
    t = state.es_tests_table(tests, ["main", "sup1"], wild)
    assert t["Pre-trend p (wild)"].tolist() == ["0.0800", "—"] and t["Post p (wild)"].tolist() == ["0.5900", "—"]
    assert t["Pre-trend p"].tolist() == ["0.0002", "0.0002"]                                         # the analytic column is untouched
    assert state.es_tests_table(tests, ["main"])["Pre-trend p (wild)"].tolist() == ["—"]


def test_store_event_study_extras(store):
    x = store.event_study_extras("national_conus", 1)
    if "wild" not in x:
        pytest.skip("run `tda-panel wildboot` first")
    w = x["wild"]
    assert w.p_wild.between(0, 1).all() and set(w.test) >= {"pre", "post"}
    e = store.event_study("national_conus", 1)
    if e is not None:                                                                                # same statistics as fixest's
        j = w[w.test.isin(["pre", "post"])].merge(e[1], on=["spec", "test"], suffixes=("", "_r"))
        assert len(j) and np.allclose(j.stat, j.stat_r, rtol=1e-6)
    assert store.event_study_extras("state:06", 1) == {}


# ---- distances, merge tree, methods tabs -------------------------------------------------------------------------------
def test_distance_matrix_and_figures():
    d = pd.DataFrame([(0, "bottleneck", a, b, abs(a - b) / 10) for a in (2018, 2019, 2021) for b in (2018, 2019, 2021) if a <= b]
                     + [(1, "bottleneck", 2018, 2019, 0.5)], columns=["dim", "metric", "a", "b", "value"])
    m = state.distance_matrix(d, 0, "bottleneck")
    assert np.allclose(m.to_numpy(), m.to_numpy().T) and (np.diag(m) == 0).all() and m.loc[2021, 2018] == pytest.approx(0.3)
    assert plots.distance_heatmap(m).data[0].type == "heatmap" and len(plots.distance_heatmap(None).data) == 0
    fig = plots.consecutive_figure(d, 0, "bottleneck", floor=0.46, covid_years=[2020])
    assert list(fig.data[0].x) == [2019] and list(fig.data[0].y) == [pytest.approx(0.1)]             # 2018 -> 2019 only: 2021 is not consecutive
    assert any(s.type == "line" for s in fig.layout.shapes) and len(plots.consecutive_figure(None, 0, "bottleneck").data) == 0


def test_tree_layout_and_figure():
    c = state.filter_classes(classes())                                                              # A (essential), C dies at 1.5, the third at 0.9
    tree = pd.DataFrame({"child_peak_fips": ["01005", "01001"], "parent_peak_fips": ["01003", "01005"], "merge_level": [1.5, 0.9],
                         "col_fips": ["01001", "01007"]})
    L = state.tree_layout(c, tree, 10)
    assert sorted(L.x) == [0, 1, 2] and L.x[L.peak_fips == "01003"].iloc[0] == 0                     # the root is placed first
    par = dict(zip(L.peak_fips, L.shown_parent))
    assert par["01003"] is None and par["01005"] == "01003" and par["01001"] == "01005"
    L2 = state.tree_layout(c, tree, 2)                                                               # the smallest class is dropped
    assert len(L2) == 2 and "01001" not in set(L2.peak_fips)
    skip = state.tree_layout(c[c.peak_fips != "01005"], tree, 10)                                    # hidden parent: link to the nearest shown ancestor
    assert dict(zip(skip.peak_fips, skip.shown_parent))["01001"] == "01003"
    L["parent_name"] = L.shown_parent.map(NAMES)
    fig = plots.merge_tree_figure(L, "H0:01005")
    assert [t.name for t in fig.data] == ["tree", "other peaks", "EHE county peak", "selected"]
    ys = [y for y in fig.data[0].y if y is not None]
    assert all(np.isfinite(ys)) and max(ys) == 3.0 and min(ys) < 0.9                                 # bars hang DOWN from the peaks; root to the floor
    assert list(fig.data[3].y) == [2.0] and len(plots.merge_tree_figure(None).data) == 4


def test_methods_math_is_protected_and_labels_are_generic():
    from modules import methods
    body, maths = methods.protect_math(r"Let $a_b = c^*$ and $$\sum_i x_i \tag{1}$$ then *done*.")
    assert "$" not in body and len(maths) == 2 and "a_b = c^*" in maths[0] and maths[1].startswith('<span class="math">\\[')
    page = methods.render(r"Let $a_b * c_d$ and *done*.")
    assert "a_b * c_d" in page and "<em>done</em>" in page and "MATHPLACEHOLDER" not in page          # markdown never touched the formula
    assert state.geo_label("state:06").startswith("CA") and state.geo_label("state:48").startswith("TX") and "National" in state.geo_label("national_conus")


def test_store_distances_and_merge_tree(store):
    d = store.distances("national_conus", "eb_global", 1, "hiv_diagnoses")
    if d is None:
        pytest.skip("run `tda-panel distances` first")
    m = state.distance_matrix(d, 0, "bottleneck")
    assert m.shape == (17, 17) and m.notna().all().all()
    key = ("national_conus", "eb_global", 1, 2019, "hiv_diagnoses")
    t = store.merge_tree(*key)
    c = state.filter_classes(store.classes(*key, 0))
    assert set(t.child_peak_fips) >= set(c.peak_fips[~c.essential])                                  # every finite class on display has a parent row
    L = state.tree_layout(c, t, 40)
    assert L.x.notna().all() and sorted(L.x) == list(range(40)) and L.shown_parent.isna().sum() == 1
    fin = L[~L.essential]
    birth = dict(zip(L.peak_fips, L.birth))
    assert all(birth[q] >= b for q, b in zip(fin.shown_parent, fin.birth))                           # elder rule: a class merges into a higher peak
