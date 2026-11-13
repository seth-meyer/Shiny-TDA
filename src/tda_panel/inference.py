"""Inference for the fixed-pair event study without R packages (DECISIONS P5-o..q).

1. `fit`: the same two-way fixed-effects regression that `r/event_study_fixed_pairs.R` runs with fixest,
       y_pt = a_p + g_t + sum_k beta_k 1[event_time = k] treat_p + e_pt,
   by the within transformation and OLS, with the cluster-robust (CR1) covariance. `check_against_r` asserts that the
   coefficients equal fixest's, so the bootstrap below is run on a regression known to be the same one.
2. `wild_test`: the wild cluster restricted bootstrap (WCR; Cameron, Gelbach & Miller 2008) of a Wald statistic for
   H0: beta_S = 0. Fit the model with H0 imposed, keep its fitted values and residuals, flip the sign of each cluster's
   residuals at random (Rademacher weights), rebuild y*, re-estimate the unrestricted model, and recompute the Wald
   statistic with its own cluster-robust covariance. The p-value is the share of bootstrap statistics at least as large
   as the observed one. Imposing the null and studentising are what make it reliable with few (treated) clusters.

No sign convention is involved here: outcomes are read from the pair panel as stored.

# R: fwildclusterboot::boottest(m, param = ..., clustid = ~state_fips_peak, B = 9999, type = "rademacher", impose_null = TRUE)
#    (mboottest() for the joint tests). That package would not install for Seth's R, hence this module.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from .config import Config

REF = -1                      # reference event time (2019), as in the R script
PRE_START = 2012              # P5-n


def load_panel(cfg: Config, geo_id: str, window: int, drop_covid: bool = True) -> pd.DataFrame:
    """The estimation sample of the R script: pair panel for one window joined to pair attributes, 2020 dropped."""
    tag = geo_id.replace(":", "_")
    d = cfg.data / "derived" / "pairs"
    pairs = pd.read_parquet(d / f"fixed_pairs_{tag}.parquet")
    panel = pd.read_parquet(d / f"pair_panel_{tag}.parquet")
    p = panel[panel.window == window].merge(pairs[["pair_id", "col_published_at_definition", "graph_distance"]], on="pair_id", validate="m:1")
    if drop_covid:
        p = p[~p.covid_regime]
    if window > 1:
        p = p[~p.window_straddles_start]
    return p.reset_index(drop=True)


def specs(d: pd.DataFrame) -> dict[str, tuple[str, pd.DataFrame, str]]:
    """name -> (outcome column, sample, label). Must stay identical to the `specs` list in r/event_study_fixed_pairs.R."""
    late = d[d.year >= PRE_START]
    return {
        "main": ("prominence", d, "main"), "sup1": ("prominence_sup1", d, "suppressed = 1"), "sup4": ("prominence_sup4", d, "suppressed = 4"),
        "colpub": ("prominence", d[d.col_published_at_definition], "col published"),
        "adjacent": ("prominence", d[d.graph_distance == 1], "adjacent pairs"),
        "f_peak": ("f_peak", d, "f(peak) only"), "f_col": ("f_col", d, "f(col) only"),
        "f_peak_2012": ("f_peak", late, f"f(peak), {PRE_START} onward"), "prom_2012": ("prominence", late, f"prominence, {PRE_START} onward"),
    }


@dataclass
class Fit:
    """A fitted event study. Arrays are laid out pair x year (balanced panel), so the within transformation is exact."""
    ks: list[int]             # event times with a coefficient (reference excluded), ascending
    beta: np.ndarray          # (K,)
    V: np.ndarray             # (K, K) cluster-robust covariance (CR1)
    X: np.ndarray             # (P, T, K) within-transformed regressors
    y: np.ndarray             # (P, T) within-transformed outcome
    cluster: np.ndarray       # (P,) cluster code of each pair
    G: int
    n: int

    @property
    def se(self) -> np.ndarray:
        return np.sqrt(np.diag(self.V))


def within(a: np.ndarray) -> np.ndarray:
    """Two-way within transformation of an array whose first two axes are (pair, year): subtract pair means and year means,
    add back the grand mean. Exact for a balanced panel.
    # R: fixest::demean(y, f = d[, c("pair_id", "year")])"""
    return a - a.mean(axis=1, keepdims=True) - a.mean(axis=0, keepdims=True) + a.mean(axis=(0, 1), keepdims=True)


def _design(d: pd.DataFrame, y: str):
    d = d.sort_values(["pair_id", "year"])
    pairs, years = d.pair_id.unique(), np.sort(d.year.unique())
    P, T = len(pairs), len(years)
    if len(d) != P * T or d.duplicated(["pair_id", "year"]).any():
        raise ValueError("the panel must be balanced (every pair in every year)")
    et = d.event_time.to_numpy().reshape(P, T)
    assert (et == et[0]).all()
    treat = d.treat_diff.to_numpy(dtype=float).reshape(P, T)
    ks = [int(k) for k in et[0] if k != REF]
    X = np.stack([(et == k) * treat for k in ks], axis=2)
    cl = d.state_fips_peak.to_numpy().reshape(P, T)
    assert (cl == cl[:, :1]).all(), "a pair must stay in one cluster"
    codes, _ = pd.factorize(cl[:, 0])
    return ks, X, d[y].to_numpy(dtype=float).reshape(P, T), codes


def _crv(Xw: np.ndarray, resid: np.ndarray, cluster: np.ndarray, G: int, bread: np.ndarray, n: int) -> np.ndarray:
    """CR1 sandwich. resid may carry trailing bootstrap axes: (P, T) -> (K, K); (P, T, B) -> (B, K, K).
    Small-sample factor G/(G-1) x (n-1)/(n-K-T): the T year effects are counted, the pair effects are not because they are
    nested in the clusters. This is fixest's default and reproduces its standard errors exactly (tested); a common factor
    cancels in the bootstrap p-values in any case."""
    K, T = Xw.shape[2], Xw.shape[1]
    s = np.einsum("ptk,pt...->pk...", Xw, resid)                       # score of each pair
    S = np.zeros((G,) + s.shape[1:])
    np.add.at(S, cluster, s)                                           # score of each cluster
    c = G / (G - 1) * (n - 1) / (n - K - T)
    if resid.ndim == 2:
        return c * bread @ (S.T @ S) @ bread
    meat = np.einsum("gkb,glb->bkl", S, S)
    return c * np.einsum("ij,bjk,kl->bil", bread, meat, bread)


def fit(d: pd.DataFrame, y: str) -> Fit:
    ks, X, Y, cluster = _design(d, y)
    Xw, yw = within(X), within(Y)
    K = len(ks)
    X2 = Xw.reshape(-1, K)
    bread = np.linalg.inv(X2.T @ X2)
    beta = bread @ X2.T @ yw.ravel()
    G, n = int(cluster.max()) + 1, X2.shape[0]
    V = _crv(Xw, yw - Xw @ beta, cluster, G, bread, n)
    return Fit(ks, beta, V, Xw, yw, cluster, G, n)


def wald(beta: np.ndarray, V: np.ndarray, idx: list[int]) -> np.ndarray:
    """F-form Wald statistic beta_S' V_SS^{-1} beta_S / q; beta may be (K,) or (B, K) with V (K, K) or (B, K, K)."""
    b, v = beta[..., idx], V[..., idx, :][..., :, idx]
    return np.einsum("...i,...ij,...j->...", b, np.linalg.inv(v), b) / len(idx)


def wild_test(m: Fit, idx: list[int], B: int = 9999, seed: int = 0, chunk: int = 500) -> dict:
    """WCR bootstrap of H0: beta_idx = 0. Returns the observed F, its analytic p-value (F with q and G-1 df, as fixest reports),
    and the wild bootstrap p-value."""
    K, q = len(m.ks), len(idx)
    keep = [j for j in range(K) if j not in idx]
    X2, y2 = m.X.reshape(-1, K), m.y.ravel()
    if keep:                                                           # restricted fit: the null imposed
        Xr = X2[:, keep]
        fitted = (Xr @ np.linalg.lstsq(Xr, y2, rcond=None)[0]).reshape(m.y.shape)
    else:
        fitted = np.zeros_like(m.y)
    u0 = m.y - fitted
    bread = np.linalg.inv(X2.T @ X2)
    F = float(wald(m.beta, m.V, idx))
    rng = np.random.default_rng(seed)
    Fs = []
    for start in range(0, B, chunk):
        b = min(chunk, B - start)
        w = rng.choice([-1.0, 1.0], size=(m.G, b))[m.cluster]          # (P, b): one sign per cluster and draw
        ystar = within(fitted[:, :, None] + u0[:, :, None] * w[:, None, :])   # the weighted residuals are not year-demeaned: redo it
        beta_s = np.einsum("kl,ptl,ptb->bk", bread, m.X, ystar)
        resid = ystar - np.einsum("ptk,bk->ptb", m.X, beta_s)
        Fs.append(wald(beta_s, _crv(m.X, resid, m.cluster, m.G, bread, m.n), idx))
    Fs = np.concatenate(Fs)
    return {"stat": F, "df1": q, "df2": m.G - 1, "p_analytic": float(stats.f.sf(F, q, m.G - 1)), "p_wild": float(np.mean(Fs >= F)), "B": B}


def run(cfg: Config, geo_id: str, window: int, B: int = 9999, B_single: int = 1999, seed: int | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(joint and single-coefficient tests with wild p-values, coefficient table) for every specification.
    B draws for the two joint tests, B_single for each single coefficient (there are many of those)."""
    seed = int(cfg["bootstrap"]["seed"]) if seed is None else seed
    d = load_panel(cfg, geo_id, window)
    rows, coefs = [], []
    for i, (name, (y, sample, label)) in enumerate(specs(d).items()):
        m = fit(sample, y)
        tr = sample[sample.treat_diff != 0]
        base = {"spec": name, "label": label, "outcome": y, "window": window, "geo_id": geo_id, "n_obs": m.n, "n_clusters": m.G,
                "n_pairs": sample.pair_id.nunique(), "n_treated_pairs": tr.pair_id.nunique(), "n_treated_clusters": tr.state_fips_peak.nunique()}
        hyp = {"pre": [j for j, k in enumerate(m.ks) if k < REF], "post": [j for j, k in enumerate(m.ks) if k > 0]}
        hyp.update({f"k={k}": [j] for j, k in enumerate(m.ks)})
        for h, (test, idx) in enumerate(hyp.items()):
            r = wild_test(m, idx, B if test in ("pre", "post") else B_single, seed + 1000 * i + h)
            rows.append({**base, "test": test, "event_time": m.ks[idx[0]] if len(idx) == 1 and test.startswith("k=") else np.nan, **r})
        coefs.append(pd.DataFrame({"spec": name, "event_time": m.ks, "estimate": m.beta, "se": m.se}))
    return pd.DataFrame(rows), pd.concat(coefs, ignore_index=True)


def check_against_r(coefs: pd.DataFrame, r_coefs: pd.DataFrame, tol: float = 1e-8) -> pd.DataFrame:
    """Raises unless every coefficient equals fixest's. Returns per-spec max |difference| and the ratio of standard errors."""
    m = coefs.merge(r_coefs[["spec", "event_time", "estimate", "se"]], on=["spec", "event_time"], suffixes=("", "_r"), validate="1:1")
    if len(m) != len(coefs) or len(m) != len(r_coefs[r_coefs.spec.isin(coefs.spec.unique())]):
        raise AssertionError("Python and R do not estimate the same set of coefficients")
    out = m.assign(diff=(m.estimate - m.estimate_r).abs(), ratio=m.se / m.se_r).groupby("spec").agg(
        max_abs_diff=("diff", "max"), se_ratio_min=("ratio", "min"), se_ratio_max=("ratio", "max")).reset_index()
    if (out.max_abs_diff > tol).any() or not np.allclose(out[["se_ratio_min", "se_ratio_max"]], 1.0, atol=1e-6):
        raise AssertionError(f"coefficients or standard errors differ from fixest:\n{out.to_string()}")
    return out
