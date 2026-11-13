"""BYM2 smoothing in Stan with interval-censored cells (DECISIONS P4-a). Optional: needs cmdstanpy + CmdStan.

Why Stan and not INLA: INLA could not be installed (DECISIONS G0-7), and Stan handles the 1-4 censoring exactly, cell by cell.
Output schema matches the EB tables (`smoothed_bym2_w<window>_<geo>.parquet`), for the window-end years requested.

# R: the same model runs from R with cmdstanr::cmdstan_model("stan/bym2_censored.stan")$sample(data = ...).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import pipeline_smooth as psm
from .config import Config
from .geography import geo_dir


def scaling_factor(n: int, edges: np.ndarray) -> float:
    """Geometric mean of the marginal variances of the ICAR precision's generalized inverse (connected graph)."""
    Q = np.zeros((n, n))
    for i, j in edges:
        Q[i, j] -= 1.0
        Q[j, i] -= 1.0
    np.fill_diagonal(Q, -Q.sum(axis=1))
    var = np.diag(np.linalg.pinv(Q, hermitian=True))
    return float(np.exp(np.mean(np.log(var))))


def stan_data(cells: pd.DataFrame, verts: pd.DataFrame, edges: pd.DataFrame, scale: float) -> dict:
    idx = dict(zip(verts.fips, verts.vertex_index + 1))                      # Stan is 1-based
    c = cells[cells.lo.notna() & (cells.n > 0)].copy()
    c["u"] = c.unit.map(idx)
    x, s = c[c.lo == c.hi], c[c.lo < c.hi]
    return {"N": len(verts), "E": len(edges), "node1": (edges.i + 1).tolist(), "node2": (edges.j + 1).tolist(), "scaling_factor": scale,
            "Cx": len(x), "unit_x": x.u.tolist(), "y_x": x.lo.astype(int).tolist(), "log_n_x": np.log(x.n).tolist(),
            "Cc": len(s), "unit_c": s.u.tolist(), "lo_c": s.lo.astype(int).tolist(), "hi_c": s.hi.astype(int).tolist(), "log_n_c": np.log(s.n).tolist()}


def fit(cfg: Config, geo_id: str, indicator: str, window: int, year: int, model, chains: int = 2, warmup: int = 400, draws: int = 400,
        seed: int = 20261112, max_treedepth: int = 10, eb_row_source: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    cells, verts = psm.build_cells(cfg, geo_id, indicator)
    edges = pd.read_parquet(geo_dir(cfg, geo_id) / "edges.parquet")
    g = cells[(cells.year > year - window) & (cells.year <= year)]
    scale = scaling_factor(len(verts), edges[["i", "j"]].to_numpy())
    n = len(verts)
    inits = {"b0": -9.0, "sigma": 0.5, "rho": 0.5, "theta": [0.0] * n, "phi": [0.0] * n}    # default inits put rates near 1 per person
    f = model.sample(data=stan_data(g, verts, edges, scale), inits=inits, chains=chains, parallel_chains=chains, iter_warmup=warmup, iter_sampling=draws,
                     seed=seed, max_treedepth=max_treedepth, adapt_delta=0.9, show_progress=False, refresh=200)
    rate = f.stan_variable("rate")
    summ = f.summary(sig_figs=6)
    hyper = summ.loc[["b0", "sigma", "rho"]]
    diag = {"geo_id": geo_id, "indicator": indicator, "window": window, "year": year, "chains": chains, "draws": draws * chains,
            "divergences": int(f.method_variables()["divergent__"].sum()), "max_treedepth": max_treedepth,
            "share_at_max_treedepth": float((f.method_variables()["treedepth__"] >= max_treedepth).mean()), "warmup": warmup, "max_rhat_rate": float(summ.filter(regex=r"^rate\[", axis=0)["R_hat"].max()),
            "min_ess_bulk_rate": float(summ.filter(regex=r"^rate\[", axis=0)["ESS_bulk"].min()),
            **{f"{k}_mean": float(hyper.loc[k, "Mean"]) for k in hyper.index}, **{f"{k}_rhat": float(hyper.loc[k, "R_hat"]) for k in hyper.index},
            "scaling_factor": scale}
    out = pd.DataFrame({"vertex_index": verts.vertex_index.values, "fips": verts.fips.values, "theta_hat": rate.mean(axis=0), "theta_sd": rate.std(axis=0),
                        "f_sd": np.log(rate).std(axis=0)})
    out["f"] = np.log(out.theta_hat * 1e5)
    for k, v in (("geo_id", geo_id), ("smoothing_id", "bym2"), ("window", window), ("indicator", indicator), ("year", year), ("window_start", year - window + 1)):
        out[k] = v
    if eb_row_source is not None:                                           # carry the unit table (pop, bounds, status) from the EB file
        keep = ["fips", "pop", "pop_observed", "cases_lo", "cases_hi", "censored", "imputed", "raw_rate", "obs_status", "expected_count",
                "sd_log_delta", "is_buffer", "is_supervertex", "m_pooled"]
        src = eb_row_source[(eb_row_source.indicator == indicator) & (eb_row_source.year == year)][keep]
        out = out.merge(src, on="fips", validate="1:1")
    return out, diag
