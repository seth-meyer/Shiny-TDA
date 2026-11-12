"""Phase 2 driver: cells -> pooling windows -> global/local EB -> Data/derived/smoothed/*.parquet."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import denominators as den
from . import smoothing as sm
from .config import Config
from .geography import geo_dir

SUPER_CT = "09000"


def build_cells(cfg: Config, geo_id: str, indicator: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per (unit, place, year): exposure n and count bounds lo/hi (NA = not available)."""
    verts = pd.read_parquet(geo_dir(cfg, geo_id) / "vertices.parquet")
    panel = pd.read_parquet(cfg.data / "interim" / "panel_county_year.parquet")
    p = panel[(panel.indicator == indicator) & panel.fips.isin(verts.fips)]
    cells = pd.DataFrame({"unit": p.fips.values, "place": p.fips.values, "year": p.year.values, "n": p["pop"].astype(float).values,
                          "lo": p.cases_lo.values, "hi": p.cases_hi.values, "obs_status": p.obs_status.astype(str).values})
    if SUPER_CT in set(verts.fips):                              # Connecticut supervertex = its nine planning regions
        ct = pd.read_parquet(cfg.data / "interim" / "ct_planning_regions.parquet")
        census = den.load_census_totals(cfg.root / cfg["paths"]["denominators"])
        pop = den.ct_region_pop(ct, census, sorted(panel.year.unique()))
        c = ct[ct.indicator == indicator].merge(pop, on=["fips", "year"], validate="1:1")
        cells = pd.concat([cells, pd.DataFrame({"unit": SUPER_CT, "place": c.fips.values, "year": c.year.values, "n": c["pop"].astype(float).values,
                                                "lo": c.cases_lo.values, "hi": c.cases_hi.values, "obs_status": c.obs_status.astype(str).values})],
                          ignore_index=True)
    missing = set(verts.fips) - set(cells.unit)
    if missing or cells.n.isna().any():
        raise ValueError(f"vertices without cells or exposure: {sorted(missing)[:5]}, {int(cells.n.isna().sum())} NA exposures")
    return cells, verts


def _status(g: pd.DataFrame) -> pd.DataFrame:
    """Unit-window observation status (G0-8) from its cells."""
    c = pd.crosstab(g.unit, g.obs_status).reindex(columns=["positive", "zero", "suppressed", "not_available"], fill_value=0)
    c.columns = [f"n_cells_{k}" for k in c.columns]
    n = c.sum(axis=1)
    c["obs_status"] = np.select(
        [c.n_cells_not_available == n, c.n_cells_suppressed > 0, c.n_cells_positive > 0], ["not_available", "suppressed", "positive"], "zero")
    return c.reset_index()


def smooth_geo(cfg: Config, geo_id: str, indicator: str, window: int) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Returns ({"eb_global": df, "eb_local": df}, prior table) for every window-end year."""
    cells, verts = build_cells(cfg, geo_id, indicator)
    edges = pd.read_parquet(geo_dir(cfg, geo_id) / "edges.parquet")
    idx = dict(zip(verts.fips, verts.vertex_index))
    nb: list[list[int]] = [[] for _ in range(len(verts))]
    for i, j in zip(edges.i, edges.j):
        nb[i].append(j)
        nb[j].append(i)
    nb_arr = [np.array(x, dtype=int) for x in nb]
    years = sorted(cells.year.unique())
    out = {"eb_global": [], "eb_local": []}
    priors = []
    for t in years[window - 1:]:
        g = cells[(cells.year > t - window) & (cells.year <= t)]
        u = sm.make_units(g)
        assert list(u.ids) == list(verts.fips), "unit order must equal vertex order"
        m, A, info = sm.fit_prior_ml(u)
        mm, AM = sm.marshall_moments(((u.lo + u.hi) / 2.0)[u.available], u.N[u.available])
        priors.append({"geo_id": geo_id, "indicator": indicator, "window": window, "year": t, "m_ml": m, "A_ml": A, "a_ml": info["a"],
                       "converged": info["converged"], "at_bound": info["at_bound"], "m_marshall_mid": mm, "A_marshall_mid": AM})
        status = _status(g)
        # pooled ("global") rate of the window: total expected cases / total exposure. This is the m_t of build prompt §3.6
        # for expected counts. It differs from the prior mean m_ml, which weights counties equally (METHODS, remark EB-R2).
        g0 = sm._finish(u, np.full(len(u.ids), m), np.full(len(u.ids), A))
        m_pooled = float(g0.expected_K[u.available].sum() / u.N[u.available].sum())
        priors[-1]["m_pooled"] = m_pooled
        for sid, df in (("eb_global", g0), ("eb_local", sm.smooth_local(u, nb_arr))):
            df = df.rename(columns={"unit": "fips"}).merge(status.rename(columns={"unit": "fips"}), on="fips", validate="1:1")
            df.insert(0, "vertex_index", df.fips.map(idx))
            df["m_pooled"] = m_pooled
            df["expected_count"] = df["pop"] * m_pooled          # pop x global (pooled) rate (§3.6)
            df["sd_log_delta"] = 1.0 / np.sqrt(df.expected_count)
            df["is_buffer"] = verts.is_buffer.values
            df["is_supervertex"] = verts.is_supervertex.values
            for k, v in (("geo_id", geo_id), ("smoothing_id", sid), ("window", window), ("indicator", indicator), ("year", t), ("window_start", t - window + 1)):
                df[k] = v
            out[sid].append(df)
    return {k: pd.concat(v, ignore_index=True) for k, v in out.items()}, pd.DataFrame(priors)
