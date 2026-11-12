"""Empirical-Bayes smoothing of small-area rates with interval-censored counts (METHODS §EB; DECISIONS G0-5, G0-8).

Model for a unit i (a county, or the Connecticut supervertex) in one pooling window:

    theta_i ~ Gamma(shape a, rate b)            prior mean m = a/b, prior variance A = a/b^2
    y_c | theta_i ~ Poisson(n_c * theta_i)      independently for each cell c = (place, year) of the unit

A cell is observed exactly (y_c = k) or interval-censored (y_c in {lo_c..hi_c}, "Data suppressed": 1..4).
The posterior of theta_i is then a finite mixture of Gamma(a + K, b + N_i) over the possible totals K (METHODS eq. EB-5).
With no censoring this is exactly Marshall's shrinkage estimator theta_hat = m + C (r - m), C = A / (A + m/n).

# R: the uncensored global case is what `SpatialEpi::eBayes()` / `spdep::EBest()` compute (with moment priors).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln, logsumexp

NEG_INF = -np.inf


# ------------------------------------------------------------------ units from cells
@dataclass
class Units:
    """One row per unit. K ranges over lo .. lo + logc.shape[1] - 1; logc is -inf beyond the unit's own range."""
    ids: np.ndarray          # unit identifiers (vertex fips)
    N: np.ndarray            # exposure summed over AVAILABLE cells
    N_all: np.ndarray        # exposure summed over all cells (for expected counts)
    lo: np.ndarray           # smallest possible total count
    hi: np.ndarray           # largest possible total count
    logc: np.ndarray         # (n_units, width) log c_K, see _unit_logc
    available: np.ndarray    # False if no cell of the unit is observed at all

    @property
    def censored(self) -> np.ndarray:
        return self.available & (self.hi > self.lo)


def _logconv(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """log of the convolution of exp(a) and exp(b)."""
    out = np.full(len(a) + len(b) - 1, NEG_INF)
    for j, bj in enumerate(b):
        out[j:j + len(a)] = np.logaddexp(out[j:j + len(a)], a + bj)
    return out


def _unit_logc(n: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """log c_K for K = sum(lo) .. sum(hi), c_K = sum over (k_c) with sum k_c = K of prod_c n_c^{k_c} / k_c!.

    Exactly observed cells (lo == hi) contribute a factor that does not depend on K; it is dropped
    (it cancels in the posterior and is constant in (a, b) in the likelihood).
    """
    out = np.zeros(1)
    for nc, l, h in zip(n, lo, hi):
        if h > l:
            k = np.arange(l, h + 1)
            out = _logconv(out, k * np.log(nc) - gammaln(k + 1))
    return out - out.max()                                    # normalise for numerical comfort (constant in K)


def make_units(cells: pd.DataFrame) -> Units:
    """cells: columns unit, n, lo, hi (lo/hi NA where the cell is not available). One or more cells per unit."""
    ids, N, N_all, LO, HI, LC, AV = [], [], [], [], [], [], []
    for unit, g in cells.groupby("unit", sort=True):
        ok = g.lo.notna().to_numpy()
        n = g.n.to_numpy(dtype=float)
        lo = g.lo.to_numpy(dtype=float, na_value=0.0).astype(int)
        hi = g.hi.to_numpy(dtype=float, na_value=0.0).astype(int)
        ids.append(unit)
        N_all.append(n.sum())
        AV.append(bool(ok.any()))
        N.append(n[ok].sum())
        LO.append(int(lo[ok].sum()))
        HI.append(int(hi[ok].sum()))
        LC.append(_unit_logc(n[ok], lo[ok], hi[ok]) if ok.any() else np.zeros(1))
    width = max(len(x) for x in LC)
    logc = np.full((len(ids), width), NEG_INF)
    for r, x in enumerate(LC):
        logc[r, :len(x)] = x
    return Units(np.array(ids, dtype=object), np.array(N), np.array(N_all), np.array(LO), np.array(HI), logc, np.array(AV))


# ------------------------------------------------------------------ likelihood and posterior
def _log_terms(u: Units, a, b):
    """log[c_K Gamma(a+K) (b+N)^{-(a+K)}] for every unit and K (shape n_units x width). a, b scalar or per-unit."""
    a = np.broadcast_to(np.asarray(a, dtype=float), u.N.shape)[:, None]
    b = np.broadcast_to(np.asarray(b, dtype=float), u.N.shape)[:, None]
    K = u.lo[:, None] + np.arange(u.logc.shape[1])[None, :]
    return u.logc + gammaln(a + K) - (a + K) * np.log(b + u.N[:, None]), K, a, b


def loglik(u: Units, a: float, b: float) -> float:
    """Marginal log-likelihood of (a, b), censoring respected, up to a constant (METHODS eq. EB-6)."""
    T, _, aa, bb = _log_terms(u, a, b)
    ll = logsumexp(T, axis=1) - gammaln(aa[:, 0]) + aa[:, 0] * np.log(bb[:, 0])
    return float(ll[u.available].sum())


def posterior(u: Units, a, b) -> pd.DataFrame:
    """Posterior mean and sd of theta, and E[K | data], per unit (METHODS eq. EB-5). Unavailable units get the prior."""
    T, K, aa, bb = _log_terms(u, a, b)
    W = np.exp(T - logsumexp(T, axis=1, keepdims=True))
    rate = bb + u.N[:, None]
    mean = (W * (aa + K) / rate).sum(1)
    second = (W * (aa + K) * (aa + K + 1) / rate**2).sum(1)
    out = pd.DataFrame({"theta_hat": mean, "theta_sd": np.sqrt(np.maximum(second - mean**2, 0.0)), "expected_K": (W * K).sum(1)})
    a1, b1 = aa[:, 0], bb[:, 0]
    na = ~u.available
    out.loc[na, "theta_hat"] = (a1 / b1)[na]                  # C_i = 0  =>  theta_hat = m   (§3.6)
    out.loc[na, "theta_sd"] = (np.sqrt(a1) / b1)[na]
    out.loc[na, "expected_K"] = np.nan
    return out


# ------------------------------------------------------------------ prior estimation
def marshall_moments(y: np.ndarray, n: np.ndarray) -> tuple[float, float]:
    """Marshall (1991) method of moments, exactly as in build prompt §3.6. Returns (m, A)."""
    y, n = np.asarray(y, dtype=float), np.asarray(n, dtype=float)
    r = y / n
    m = y.sum() / n.sum()
    s2 = (n * (r - m) ** 2).sum() / n.sum()
    A = max(0.0, s2 - m / n.mean())
    return float(m), float(A)


def fit_prior_ml(u: Units) -> tuple[float, float, dict]:
    """Maximum marginal likelihood for (m, A) with interval censoring respected. Returns (m, A, info)."""
    av = u.available
    mid = (u.lo[av] + u.hi[av]) / 2.0
    m0 = max(mid.sum() / u.N[av].sum(), 1e-12)
    def nll(x):
        m, a = np.exp(x[0]), np.exp(x[1])
        return -loglik(u, a, a / m)
    best = None
    for la0 in (0.0, 2.0, -2.0):                               # a few starts; the surface is unimodal in practice
        res = minimize(nll, x0=[np.log(m0), la0], method="L-BFGS-B", bounds=[(np.log(m0) - 5, np.log(m0) + 5), (-8.0, 12.0)])
        if best is None or res.fun < best.fun:
            best = res
    m, a = float(np.exp(best.x[0])), float(np.exp(best.x[1]))
    return m, m * m / a, {"a": a, "b": a / m, "nll": float(best.fun), "converged": bool(best.success), "at_bound": bool(abs(best.x[1]) > 11.99 or best.x[1] < -7.99)}


def _ab(m, A):
    """Gamma (shape, rate) from (mean, variance). A == 0 is handled by the callers."""
    return m * m / A, m / A


# ------------------------------------------------------------------ estimators
def smooth_global(u: Units, prior: str = "ml") -> pd.DataFrame:
    """Global EB: one prior for all units.

    prior="ml"        censored marginal ML (default; DECISIONS G0-5)
    prior="marshall"  §3.6 moments; censored counts enter at their midpoint, unavailable units are left out
    """
    av = u.available
    if prior == "ml":
        m, A, _ = fit_prior_ml(u)
    elif prior == "marshall":
        m, A = marshall_moments(((u.lo + u.hi) / 2.0)[av], u.N[av])
    else:
        raise ValueError(prior)
    return _finish(u, np.full(len(u.ids), m), np.full(len(u.ids), A))


def smooth_local(u: Units, neighbours: list[np.ndarray], prior: str = "ml") -> pd.DataFrame:
    """Local EB: unit i's prior moments come from i and its nerve neighbours (Marshall moments).

    Censored counts enter the neighbourhood moments at E[K_j | data_j] under the global fit (one EM-type step);
    unit i's own censoring is then treated exactly. Unavailable neighbours are left out. If the neighbourhood has
    no cases (local mean 0) the unit falls back to the global prior (`local_fallback`).
    """
    g = smooth_global(u, prior)
    y_star = np.where(u.censored, g.expected_K.to_numpy(), u.lo.astype(float))
    m_i, A_i = np.empty(len(u.ids)), np.empty(len(u.ids))
    for i, nb in enumerate(neighbours):
        idx = np.concatenate(([i], nb)).astype(int)
        idx = idx[u.available[idx]]
        if len(idx) == 0 or u.N[idx].sum() == 0:
            m_i[i], A_i[i] = g.m.iloc[i], 0.0
        else:
            m_i[i], A_i[i] = marshall_moments(y_star[idx], u.N[idx])
    # A neighbourhood with no cases at all has local mean 0, which would give theta_hat = 0 and an undefined log.
    # Local moments are degenerate there, so those units fall back to the global prior (flagged).
    fallback = ~(m_i > 0)
    m_i[fallback], A_i[fallback] = g.m.to_numpy()[fallback], g.A.to_numpy()[fallback]
    out = _finish(u, m_i, A_i)
    out["local_fallback"] = fallback
    out["m_global"] = g.m.to_numpy()
    return out


def _finish(u: Units, m: np.ndarray, A: np.ndarray) -> pd.DataFrame:
    pos = (A > 0) & (m > 0)
    a = np.where(pos, m * m / np.where(pos, A, 1.0), 1.0)
    b = np.where(pos, m / np.where(pos, A, 1.0), 1.0)
    post = posterior(u, a, b)
    theta = np.where(pos, post.theta_hat, m)                   # A = 0: complete shrinkage to the prior mean
    sd = np.where(pos, post.theta_sd, 0.0)
    N = u.N
    C = np.where(pos & u.available & (N > 0), A / (A + m / np.where(N > 0, N, 1.0)), 0.0)
    out = pd.DataFrame({
        "unit": u.ids, "pop": u.N_all, "pop_observed": N, "cases_lo": u.lo, "cases_hi": u.hi,
        "censored": u.censored, "imputed": ~u.available,
        "raw_rate": np.where(u.available & ~u.censored & (N > 0), u.lo / np.where(N > 0, N, 1.0), np.nan),
        "expected_K": np.where(u.censored, post.expected_K, np.where(u.available, u.lo, np.nan)),
        "m": m, "A": A, "shrink_C": C, "theta_hat": theta, "theta_sd": sd,
    })
    out.loc[~u.available, ["cases_lo", "cases_hi"]] = pd.NA
    if not (np.isfinite(out.theta_hat).all() and (out.theta_hat > 0).all()):
        raise ValueError("non-finite or non-positive theta_hat")       # Phase 2 acceptance: log must be defined
    out["f"] = np.log(out.theta_hat * 1e5)                     # f = log(theta_hat x 100000), §3.1
    return out
