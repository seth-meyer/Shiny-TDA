"""Hotspot basins by steepest-ascent watershed (DECISIONS G4-b).

Every county points to its highest neighbour if that neighbour is higher than itself, and inherits that neighbour's peak.
Each local maximum of f therefore owns a basin, and the basins partition the map. Ties follow `filtrations.entry_rank`,
so the set of basin peaks equals the set of H0 classes in the stored diagrams (tested).

Basins are SNAPSHOTS: they are recomputed in each window and are allowed to move. They are descriptive units for
exploring how hotspots are organised over time; they are not the event-study units (those are the fixed pairs, G4-c).

# R: no off-the-shelf equivalent; the summaries are dplyr::group_by(basin_peak_fips) |> summarise().
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import ehe as ehe_mod
from . import filtrations as fl
from .config import Config
from .geography import geo_dir

RURAL = {"01", "05", "21", "28", "29", "40", "45"}


def neighbour_lists(n: int, edges: np.ndarray) -> list[list[int]]:
    nb: list[list[int]] = [[] for _ in range(n)]
    for i, j in np.asarray(edges, dtype=int):
        nb[i].append(int(j))
        nb[j].append(int(i))
    return nb


def watershed(f: np.ndarray, nb: list[list[int]]) -> np.ndarray:
    """Basin peak (vertex index) of every vertex under steepest ascent."""
    rank = fl.entry_rank(f)                                    # 0 = highest; exact tie-break by vertex index
    peak = np.arange(len(f))
    for v in np.argsort(rank):                                 # highest first: the uphill neighbour's peak is already final
        if nb[v]:
            best = min(nb[v], key=lambda y: rank[y])
            if rank[best] < rank[v]:
                peak[v] = peak[best]
    return peak


def snapshot(cfg: Config, geo_id: str, smoothing_id: str, window: int, year: int, indicator: str = "hiv_diagnoses") -> tuple[pd.DataFrame, pd.DataFrame]:
    """(county -> basin assignment, one row per basin) for one window."""
    tag = geo_id.replace(":", "_")
    d = geo_dir(cfg, geo_id)
    verts, edges = pd.read_parquet(d / "vertices.parquet"), pd.read_parquet(d / "edges.parquet")
    s = pd.read_parquet(cfg.data / "derived" / "smoothed" / f"smoothed_{smoothing_id}_w{window}_{tag}.parquet")
    s = s[(s.indicator == indicator) & (s.year == year)].sort_values("vertex_index").reset_index(drop=True)
    if list(s.fips) != list(verts.fips):
        raise ValueError(f"no complete surface for {geo_id} {smoothing_id} w{window} {year}")
    ehe = ehe_mod.load_ehe(cfg.ref / "ehe_phase1.csv")
    local = set(ehe.fips[ehe.type != "state"])
    peak = watershed(s.f.to_numpy(), neighbour_lists(len(verts), edges[["i", "j"]].to_numpy()))
    fips = verts.fips.to_numpy()
    a = pd.DataFrame({
        "fips": fips, "vertex_index": verts.vertex_index.values, "basin_peak_fips": fips[peak], "is_peak": peak == np.arange(len(fips)),
        "f": s.f.values, "pop13": s["pop"].values / window, "cases_lo": s.cases_lo.astype(float).values, "cases_hi": s.cases_hi.astype(float).values,
        "obs_status": s.obs_status.values, "expected_count": s.expected_count.values, "is_buffer": verts.is_buffer.values,
        "ehe_county": np.isin(fips, list(local)), "ehe_rural_state": np.array([x[:2] in RURAL for x in fips])})
    a["ehe_rural_state"] &= ~a.ehe_county                      # mutually exclusive: local jurisdiction first
    a["f_gap_to_peak"] = a.basin_peak_fips.map(a.set_index("fips").f) - a.f

    w = a.assign(p_local=a.pop13 * a.ehe_county, p_rural=a.pop13 * a.ehe_rural_state, sup=a.obs_status == "suppressed", core=~a.is_buffer)
    b = w.groupby("basin_peak_fips").agg(counties=("fips", "size"), core_counties=("core", "sum"), pop13=("pop13", "sum"), cases_lo=("cases_lo", "sum"), cases_hi=("cases_hi", "sum"),
                                         ehe_counties=("ehe_county", "sum"), p_local=("p_local", "sum"), p_rural=("p_rural", "sum"),
                                         suppressed_counties=("sup", "sum"), f_min=("f", "min")).reset_index()
    b["share_pop_ehe_county"] = b.p_local / b.pop13
    b["share_pop_rural_state"] = b.p_rural / b.pop13
    b["share_pop_ehe_any"] = b.share_pop_ehe_county + b.share_pop_rural_state
    b["rate_lo_per100k"] = b.cases_lo / (b.pop13 * window) * 1e5         # basin-pooled rate, bounds from suppression
    b["rate_hi_per100k"] = b.cases_hi / (b.pop13 * window) * 1e5
    pk = a.set_index("fips")
    b["peak_name"] = b.basin_peak_fips.map(dict(zip(verts.fips, verts.name)))
    for col, src in (("peak_f", "f"), ("peak_pop13", "pop13"), ("peak_expected", "expected_count"), ("peak_status", "obs_status"),
                     ("peak_is_ehe_county", "ehe_county"), ("peak_is_buffer", "is_buffer")):
        b[col] = b.basin_peak_fips.map(pk[src])
    b["relief"] = b.peak_f - b.f_min                           # peak minus the lowest county in its basin (log points)
    # prominence and col of the peak's H0 class, when the diagrams exist
    dg_file = cfg.data / "derived" / "diagrams" / f"diagrams_{tag}_{smoothing_id}_w{window}.parquet"
    if dg_file.exists():
        dg = pd.read_parquet(dg_file)
        dg = dg[(dg.indicator == indicator) & (dg.year == year) & (dg.dim == 0)]
        b = b.merge(pd.DataFrame({"basin_peak_fips": dg.birth_fips.values, "prominence": dg.persistence.replace(np.inf, np.nan).values,
                                  "essential": dg.essential.values, "col_fips": dg.death_fips.values, "col_status": dg.death_status.values}),
                    on="basin_peak_fips", how="left")
    b = b.drop(columns=["p_local", "p_rural"]).sort_values("pop13", ascending=False).reset_index(drop=True)
    for df in (a, b):
        for k, v in (("geo_id", geo_id), ("smoothing_id", smoothing_id), ("window", window), ("year", year), ("window_start", year - window + 1), ("indicator", indicator)):
            df[k] = v
    return a, b


def transitions(assign: pd.DataFrame) -> pd.DataFrame:
    """Between consecutive snapshots: how much of the population keeps the same basin peak."""
    snaps = sorted(assign.year.unique())
    wide = assign.pivot(index="fips", columns="year", values="basin_peak_fips")
    pop = assign.groupby("fips").pop13.mean()
    rows = []
    for y0, y1 in zip(snaps[:-1], snaps[1:]):
        same = wide[y0] == wide[y1]
        peaks0, peaks1 = set(assign[(assign.year == y0) & assign.is_peak].fips), set(assign[(assign.year == y1) & assign.is_peak].fips)
        rows.append({"from": y0, "to": y1, "share_counties_same_basin_peak": float(same.mean()), "share_pop_same_basin_peak": float((pop * same).sum() / pop.sum()),
                     "peaks_from": len(peaks0), "peaks_to": len(peaks1), "peaks_in_both": len(peaks0 & peaks1)})
    return pd.DataFrame(rows)
