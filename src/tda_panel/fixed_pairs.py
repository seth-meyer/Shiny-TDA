"""Fixed peak–col pairs and the pair panel (build prompt §3.7; DECISIONS D8, G4-c).

Pairs are DEFINED once, from the pre-period diagram (global EB, 3-year window ending 2014), and then followed through every
year whether or not the pairing still holds:   p_vt = f_t(peak) - f_t(col).
The definition window must not overlap the EHE selection years (2016-2017): selected counties were high then and regress
to the mean afterwards, which would mechanically flatten any pair defined in those years.

G4-c mitigations carried here: peak/col observation status per pair-year, `col_published`, prominence recomputed with every
suppressed count at 1 and at 4, and the peak-col graph distance (the col is often far from the peak).

# R: the panel is consumed by r/event_study_fixed_pairs.R (fixest::feols).
"""
from __future__ import annotations

from collections import deque

import numpy as np
import pandas as pd

from . import ehe as ehe_mod
from . import pipeline_smooth as psm
from . import smoothing as sm
from .config import Config
from .geography import geo_dir

RURAL = {"01", "05", "21", "28", "29", "40", "45"}
INDICATOR = "hiv_diagnoses"
SMOOTHING = "eb_global"


def assert_window_ok(cfg: Config) -> tuple[int, int]:
    lo, hi = cfg["years"]["pre_period_window"]
    if set(range(lo, hi + 1)) & set(cfg["years"]["ehe_selection_years"]):
        raise AssertionError("fixed-pair definition window overlaps the EHE selection years")
    return lo, hi


def _graph_distance(n: int, edges: np.ndarray, src: int, dst: int) -> int:
    nb = [[] for _ in range(n)]
    for i, j in edges:
        nb[i].append(j)
        nb[j].append(i)
    dist = {src: 0}
    q = deque([src])
    while q:
        x = q.popleft()
        if x == dst:
            return dist[x]
        for y in nb[x]:
            if y not in dist:
                dist[y] = dist[x] + 1
                q.append(y)
    return -1


def define_pairs(cfg: Config, geo_id: str) -> pd.DataFrame:
    lo, hi = assert_window_ok(cfg)
    w = hi - lo + 1
    tag = geo_id.replace(":", "_")
    verts = pd.read_parquet(geo_dir(cfg, geo_id) / "vertices.parquet")
    edges = pd.read_parquet(geo_dir(cfg, geo_id) / "edges.parquet")[["i", "j"]].to_numpy()
    idx, name = dict(zip(verts.fips, verts.vertex_index)), dict(zip(verts.fips, verts.name))
    d = pd.read_parquet(cfg.data / "derived" / "diagrams" / f"diagrams_{tag}_{SMOOTHING}_w{w}.parquet")
    d = d[(d.indicator == INDICATOR) & (d.year == hi) & (d.dim == 0) & ~d.essential & ~d.zero_persistence & ~d.birth_is_buffer]
    s = pd.read_parquet(cfg.data / "derived" / "smoothed" / f"smoothed_{SMOOTHING}_w{w}_{tag}.parquet")
    s = s[(s.indicator == INDICATOR) & (s.year == hi)].set_index("fips")
    prof = pd.read_parquet(cfg.data / "interim" / "obs_status_county_profile.parquet")
    prof = prof[prof.indicator == INDICATOR].set_index("fips")
    ehe = ehe_mod.load_ehe(cfg.ref / "ehe_phase1.csv")
    local = set(ehe.fips[ehe.type != "state"])
    cv = s.theta_sd / s.theta_hat
    p = pd.DataFrame({"peak_fips": d.birth_fips.values, "col_fips": d.death_fips.values, "prominence_at_definition": d.persistence.values})
    p.insert(0, "pair_id", tag + ":" + p.peak_fips + ">" + p.col_fips)
    p["defined_window"] = f"{lo}-{hi}"
    p["peak_name"], p["col_name"] = p.peak_fips.map(name), p.col_fips.map(name)
    p["peak_pop13"] = p.peak_fips.map(s["pop"]).astype(float) / w
    p["col_pop13"] = p.col_fips.map(s["pop"]).astype(float) / w
    p["peak_expected"] = p.peak_fips.map(s.expected_count).astype(float)   # astype: an empty map is str-typed (0 pairs, e.g. state:09)
    p["z_at_definition"] = p.prominence_at_definition / np.sqrt(p.peak_fips.map(cv).astype(float) ** 2 + p.col_fips.map(cv).astype(float) ** 2)   # tooltip only (G4-a)
    p["rule_pop13_ge_20000"] = p.peak_pop13 >= 20_000                    # G4-a display toggles
    p["rule_pop13_ge_50000"] = p.peak_pop13 >= 50_000
    p["rule_expected_ge_5"] = p.peak_expected >= 5
    p["peak_status_at_definition"] = p.peak_fips.map(s.obs_status)
    p["col_status_at_definition"] = p.col_fips.map(s.obs_status)
    p["col_published_at_definition"] = p.col_status_at_definition == "positive"
    always = (prof.n_suppressed == 0) & (prof.n_not_available == 0)
    p["col_published_every_year"] = p.col_fips.map(always).fillna(False).astype(bool)
    p["graph_distance"] = [_graph_distance(len(verts), edges, idx[a], idx[b]) for a, b in zip(p.peak_fips, p.col_fips)]
    for who in ("peak", "col"):
        f = p[f"{who}_fips"]
        p[f"{who}_ehe_county"] = f.isin(local)
        p[f"{who}_ehe_any"] = f.isin(local) | f.str[:2].isin(RURAL)
    p["state_fips_peak"] = p.peak_fips.str[:2]
    p["geo_id"] = geo_id
    assert p.pair_id.is_unique and p.peak_fips.is_unique
    return p.sort_values("prominence_at_definition", ascending=False).reset_index(drop=True)


def _variant_surface(cfg: Config, geo_id: str, window: int, verts: pd.DataFrame, value: int) -> pd.DataFrame:
    """f by (year, fips) with every suppressed cell set to exactly `value` (1 or 4), global EB."""
    cells, _ = psm.build_cells(cfg, geo_id, INDICATOR)
    cens = cells.lo.notna() & (cells.lo < cells.hi)
    cells.loc[cens, ["lo", "hi"]] = value
    out = []
    for t in sorted(cells.year.unique())[window - 1:]:
        u = sm.make_units(cells[(cells.year > t - window) & (cells.year <= t)])
        assert list(u.ids) == list(verts.fips)
        out.append(pd.DataFrame({"year": t, "fips": u.ids, "f": sm.smooth_global(u).f.to_numpy()}))
    return pd.concat(out, ignore_index=True)


def pair_panel(cfg: Config, geo_id: str, pairs: pd.DataFrame, window: int, bounds: bool = True) -> pd.DataFrame:
    tag = geo_id.replace(":", "_")
    start = cfg["years"]["ehe_start_year"]
    verts = pd.read_parquet(geo_dir(cfg, geo_id) / "vertices.parquet")
    s = pd.read_parquet(cfg.data / "derived" / "smoothed" / f"smoothed_{SMOOTHING}_w{window}_{tag}.parquet")
    s = s[s.indicator == INDICATOR]
    f = s.pivot(index="fips", columns="year", values="f")
    st = s.pivot(index="fips", columns="year", values="obs_status")
    d = pd.read_parquet(cfg.data / "derived" / "diagrams" / f"diagrams_{tag}_{SMOOTHING}_w{window}.parquet")
    d = d[(d.indicator == INDICATOR) & (d.dim == 0)]
    now_col = d.set_index(["year", "birth_fips"]).death_fips                   # the col each peak has in year t, if it is a peak at all
    variants = {v: _variant_surface(cfg, geo_id, window, verts, v).pivot(index="fips", columns="year", values="f") for v in ((1, 4) if bounds else ())}
    rows = []
    for y in f.columns:
        r = pd.DataFrame({"pair_id": pairs.pair_id.values, "year": y, "window": window, "window_start": y - window + 1})
        r["f_peak"], r["f_col"] = f[y].reindex(pairs.peak_fips).values, f[y].reindex(pairs.col_fips).values
        r["prominence"] = r.f_peak - r.f_col                                    # may be negative once the pairing no longer holds
        cur = [now_col.get((y, pk)) for pk in pairs.peak_fips]
        r["peak_is_still_a_peak"] = [c is not None for c in cur]
        r["pairing_holds"] = [c == col for c, col in zip(cur, pairs.col_fips)]
        r["peak_status"], r["col_status"] = st[y].reindex(pairs.peak_fips).values, st[y].reindex(pairs.col_fips).values
        r["col_published"] = r.col_status == "positive"
        for v, fv in variants.items():
            r[f"prominence_sup{v}"] = fv[y].reindex(pairs.peak_fips).values - fv[y].reindex(pairs.col_fips).values
        post = int(y >= start)
        r["post"] = post
        r["window_straddles_start"] = (y >= start) & (y - window + 1 < start)
        r["event_time"] = y - start
        for kind in ("county", "any"):
            dp, dc = pairs[f"peak_ehe_{kind}"].values.astype(int) * post, pairs[f"col_ehe_{kind}"].values.astype(int) * post
            suf = "" if kind == "county" else "_any"
            r[f"D_peak{suf}"], r[f"D_col{suf}"], r[f"D_diff{suf}"] = dp, dc, dp - dc
        r["treat_diff"] = pairs.peak_ehe_county.values.astype(int) - pairs.col_ehe_county.values.astype(int)   # time-invariant, for i(event_time, treat_diff)
        r["state_fips_peak"] = pairs.state_fips_peak.values
        r["covid_regime"] = bool(set(range(y - window + 1, y + 1)) & set(cfg["years"]["covid_regime"]))
        rows.append(r)
    out = pd.concat(rows, ignore_index=True)
    assert not out.duplicated(["pair_id", "year"]).any() and np.isfinite(out.prominence).all()
    return out
