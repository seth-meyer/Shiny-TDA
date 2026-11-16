"""Geography specs: US-wide nerve (cached), then national_conus and state:<fips> with buffer, islands, supervertices.

# R: sf::st_read() + spdep::poly2nb(); the supervertex/quotient and triangle steps have no off-the-shelf R equivalent.
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from . import complexes as cx
from .config import Config

CT = "09"
SUPER_SUFFIX = "000"            # supervertex id = state FIPS + "000" (the Census convention for a state total)


def geo_dir(cfg: Config, geo_id: str) -> Path:
    d = cfg.data / "derived" / "geo" / geo_id.replace(":", "_")
    d.mkdir(parents=True, exist_ok=True)
    return d


CT_REGION = r"091\d0"           # Connecticut planning regions (county-equivalents since 2022)


def ct_planning_regions(cfg: Config) -> gpd.GeoDataFrame:
    """The nine CT planning regions from TIGER/Line 2024, unmodified (DECISIONS CT-a).

    They meet the 2020 NY / MA / RI polygons along a state line that the two vintages draw a few centimetres apart, so a few
    region-neighbour pairs overlap by up to about 1 m² (13 pairs, checked 2026-11-15); `complexes.build_nerve` counts such
    slivers as line contacts (OVERLAP_TOL_DEG2). Clipping the regions to the 2020 outline was tried and is worse: overlaying
    two nearly coincident boundaries is numerically unstable and produced a 78 m² overlap. The resulting contacts match the
    Census 2025 adjacency file for all 35 pairs that involve a region (test_phase1_data).
    # R: sf::st_read("tl_2024_us_county.zip") |> dplyr::filter(grepl("^091[0-9]0$", GEOID))"""
    r = gpd.read_file(f"zip://{cfg.root / cfg['panel']['ct_regions_geometry']}")
    r = r[(r.STATEFP == CT) & r.GEOID.str.fullmatch(CT_REGION)].copy()
    if len(r) != 9:
        raise ValueError(f"expected 9 CT planning regions, found {len(r)}")
    if r.crs != "EPSG:4269":
        raise ValueError(f"CT region file CRS {r.crs}, expected EPSG:4269 like tl_2020")
    return r


def load_tiger(cfg: Config) -> gpd.GeoDataFrame:
    g = gpd.read_file(f"zip://{cfg.ref / 'tl_2020_us_county.zip'}")
    g = g[(g.STATEFP.astype(int) <= 56) | (g.STATEFP == "72")]                 # 50 states + DC + PR
    if cfg["panel"]["include_ct"]:                                              # CT-a: regions replace the legacy counties
        legacy = g.STATEFP == CT
        reg = ct_planning_regions(cfg)
        g = pd.concat([g[~legacy], reg[g.columns]], ignore_index=True)
        g = gpd.GeoDataFrame(g, geometry="geometry", crs="EPSG:4269")
    g = g.sort_values("GEOID").reset_index(drop=True)                          # deterministic vertex order = FIPS order
    g["lon"] = g.INTPTLON.astype(float)
    g["lat"] = g.INTPTLAT.astype(float)
    return g


def build_us_nerve(cfg: Config, force: bool = False) -> dict[str, pd.DataFrame]:
    """Nerve of all 2020 counties, on full-resolution TIGER/Line polygons. Cached under derived/geo/_us/."""
    d = geo_dir(cfg, "_us")
    files = {k: d / f"{k}.parquet" for k in ("vertices", "edges", "triangles")}
    if not force and all(f.exists() for f in files.values()):
        return {k: pd.read_parquet(f) for k, f in files.items()}
    g = load_tiger(cfg)
    seam = g.GEOID.str.fullmatch(CT_REGION).to_numpy() if cfg["panel"]["include_ct"] else None     # CT-a: 2024 polygons
    edges, tri = cx.build_nerve(g.geometry.values, seam=seam)
    fips = g.GEOID.values
    V = pd.DataFrame({"fips": fips, "state_fips": g.STATEFP.values, "name": g.NAMELSAD.values, "lon": g.lon, "lat": g.lat})
    E = pd.DataFrame({"fips_i": fips[edges.i], "fips_j": fips[edges.j], "contact": edges.contact, "n_components": edges.n_components})
    T = pd.DataFrame({"fips_i": fips[tri.i], "fips_j": fips[tri.j], "fips_k": fips[tri.k]})
    for k, df in (("vertices", V), ("edges", E), ("triangles", T)):
        df.to_parquet(files[k], index=False)
    return {"vertices": V, "edges": E, "triangles": T}


def _haversine_km(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(np.radians, (lon1, lat1, lon2, lat2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def build_geo(cfg: Config, geo_id: str, us: dict[str, pd.DataFrame]) -> dict:
    """Restrict the US nerve to a geography spec and write vertices/edges/triangles (+ summary)."""
    spec = cfg["geographies"][geo_id]
    V, E, T = us["vertices"], us["edges"], us["triangles"]
    nbr_pairs = pd.concat([E[["fips_i", "fips_j"]], E.rename(columns={"fips_i": "fips_j", "fips_j": "fips_i"})[["fips_i", "fips_j"]]])

    if spec["type"] == "conus":
        core = set(V.fips[~V.state_fips.isin(spec["exclude_state_fips"])])
        buffer: set[str] = set()
    elif spec["type"] == "state":
        core = set(V.fips[V.state_fips == spec["state_fips"]])
        buffer = set(nbr_pairs.fips_j[nbr_pairs.fips_i.isin(core)]) - core if spec.get("buffer") else set()   # D11
        # Fill enclaves: an outside county all of whose neighbours are already members would otherwise be a
        # structural hole (spurious H1 made by the buffer, not by the data). Iterate to a fixed point.
        nb = nbr_pairs.groupby("fips_i").fips_j.agg(set)
        while buffer:
            inside = core | buffer
            frontier = set().union(*(nb[f] for f in buffer)) - inside
            add = {f for f in frontier if nb[f] <= inside}
            if not add:
                break
            buffer |= add
    else:
        raise ValueError(spec["type"])
    members = core | buffer

    # supervertex policy for states without a usable county panel (CT: DECISIONS G0-3)
    policy = cfg["geographies"]["missing_state_policy"]
    super_states = [CT] if (not cfg["panel"]["include_ct"]) and any(f.startswith(CT) for f in members) else []
    if super_states and policy != "supervertex":
        raise NotImplementedError(f"missing_state_policy={policy} is not implemented yet")
    v = V[V.fips.isin(members)].copy()
    v["vertex_fips"] = np.where(v.state_fips.isin(super_states), v.state_fips + SUPER_SUFFIX, v.fips)
    verts = (v.groupby("vertex_fips", sort=True)
               .agg(state_fips=("state_fips", "first"), name=("name", "first"), n_members=("fips", "size"),
                    lon=("lon", "mean"), lat=("lat", "mean"), member_fips=("fips", list))
               .reset_index().rename(columns={"vertex_fips": "fips"}))
    verts["is_supervertex"] = verts.n_members > 1
    verts.loc[verts.is_supervertex, "name"] = verts.loc[verts.is_supervertex, "state_fips"].map({CT: "Connecticut (supervertex)"})
    verts["is_buffer"] = verts.member_fips.map(lambda m: all(f in buffer for f in m))
    verts.insert(0, "vertex_index", np.arange(len(verts)))                     # stable: sorted by fips
    idx = dict(zip(verts.fips, verts.vertex_index))
    to_vertex = dict(zip(v.fips, v.vertex_fips.map(idx)))

    e_in = E[E.fips_i.isin(members) & E.fips_j.isin(members)]
    t_in = T[T.fips_i.isin(members) & T.fips_j.isin(members) & T.fips_k.isin(members)]
    lab = lambda s: s.map(to_vertex).to_numpy()
    e_pairs = np.c_[lab(e_in.fips_i), lab(e_in.fips_j)]
    t_trip = np.c_[lab(t_in.fips_i), lab(t_in.fips_j), lab(t_in.fips_k)]
    n = len(verts)
    Eq, Tq = cx.quotient(n, e_pairs, t_trip, np.arange(n))                     # labels already applied; this dedupes/drops degenerate
    contact = {}
    for (a, b), c in zip(map(tuple, np.sort(e_pairs, axis=1)), e_in.contact):
        if a != b:
            contact[(a, b)] = "line" if c == "line" or contact.get((a, b)) == "line" else "point"
    edges = pd.DataFrame(Eq, columns=["i", "j"])
    edges["contact"] = [contact[e] for e in Eq]
    edges["virtual"] = False

    # islands: vertices with no neighbour in this geography
    deg = np.bincount(edges[["i", "j"]].to_numpy().ravel(), minlength=n)
    islands = verts.vertex_index[deg == 0].tolist()
    island_policy = cfg["geographies"]["islands"]
    island_rows = []
    if islands and island_policy == "connect_nearest":
        for a in islands:
            d = _haversine_km(verts.lon[a], verts.lat[a], verts.lon.values, verts.lat.values)
            d[a] = np.inf
            b = int(np.argmin(d))
            island_rows.append({"i": min(a, b), "j": max(a, b), "contact": "virtual", "virtual": True})
        edges = pd.concat([edges, pd.DataFrame(island_rows).drop_duplicates(["i", "j"])], ignore_index=True)
    elif islands and island_policy == "drop":
        raise NotImplementedError("islands: drop")
    edges = edges.sort_values(["i", "j"]).reset_index(drop=True)
    edges["fips_i"] = verts.fips.values[edges.i]
    edges["fips_j"] = verts.fips.values[edges.j]

    nerve = set(Tq)
    flag = cx.flag_triangles(edges[["i", "j"]].to_numpy())
    tri = pd.DataFrame(sorted(nerve | flag), columns=["i", "j", "k"])
    tri["in_nerve"] = [t in nerve for t in map(tuple, tri[["i", "j", "k"]].to_numpy())]
    tri["in_flag"] = [t in flag for t in map(tuple, tri[["i", "j", "k"]].to_numpy())]
    for c in "ijk":
        tri[f"fips_{c}"] = verts.fips.values[tri[c]]

    ep = edges[["i", "j"]].to_numpy()
    b_nerve = cx.betti_numbers(n, ep, tri.loc[tri.in_nerve, ["i", "j", "k"]].to_numpy())
    b_flag = cx.betti_numbers(n, ep, tri.loc[tri.in_flag, ["i", "j", "k"]].to_numpy())
    verts["degree"] = np.bincount(ep.ravel(), minlength=n)
    d = geo_dir(cfg, geo_id)
    verts.to_parquet(d / "vertices.parquet", index=False)
    edges.to_parquet(d / "edges.parquet", index=False)
    tri.to_parquet(d / "triangles.parquet", index=False)
    summary = {
        "geo_id": geo_id, "n_vertices": n, "n_core": int((~verts.is_buffer).sum()), "n_buffer": int(verts.is_buffer.sum()),
        "supervertices": verts.fips[verts.is_supervertex].tolist(),
        "n_edges": len(edges), "n_point_contact_edges": int((edges.contact == "point").sum()),
        "n_virtual_edges": int(edges.virtual.sum()),
        "islands": [{"fips": verts.fips[a], "name": verts.name[a]} for a in islands], "island_policy": island_policy,
        "n_triangles_nerve": int(tri.in_nerve.sum()), "n_triangles_flag": int(tri.in_flag.sum()),
        "n_triangles_flag_not_nerve": int((tri.in_flag & ~tri.in_nerve).sum()),
        "n_triangles_nerve_not_flag": int((tri.in_nerve & ~tri.in_flag).sum()),
        "betti_nerve": list(b_nerve), "betti_flag": list(b_flag),
    }
    (d / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def write_display_geojson(cfg: Config, geo_id: str) -> Path:
    """Display geometry from the 1:20m cartographic file (never used for topology)."""
    d = geo_dir(cfg, geo_id)
    verts = pd.read_parquet(d / "vertices.parquet")
    cb = gpd.read_file(f"zip://{cfg.ref / 'cb_2020_us_county_20m.zip'}")[["GEOID", "geometry"]]
    if cfg["panel"]["include_ct"]:                                              # CT-a: display polygons of the regions
        cb24 = gpd.read_file(f"zip://{cfg.root / cfg['panel']['ct_regions_display']}")[["GEOID", "geometry"]].to_crs(cb.crs)
        cb = pd.concat([cb[~cb.GEOID.str.startswith(CT)], cb24[cb24.GEOID.str.fullmatch(CT_REGION)]], ignore_index=True)
    m = verts[["fips", "name", "is_buffer", "is_supervertex", "member_fips"]].explode("member_fips")
    g = cb.merge(m, left_on="GEOID", right_on="member_fips", how="inner")
    g = g.dissolve(by="fips", aggfunc="first").reset_index()[["fips", "name", "is_buffer", "is_supervertex", "geometry"]]
    assert len(g) == len(verts), f"display file is missing {len(verts) - len(g)} vertices"
    out = d / "display.geojson"
    g.to_crs(4326).to_file(out, driver="GeoJSON")
    return out
