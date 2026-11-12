"""Build prompt §7 tests 12–13 and the censored-posterior tests listed in DECISIONS G0-5."""
import itertools
import math

import numpy as np
import pandas as pd
import pytest
from scipy import integrate, stats

from tda_panel import smoothing as sm


def _cells(rows):
    return pd.DataFrame(rows, columns=["unit", "n", "lo", "hi"]).astype({"lo": "Int64", "hi": "Int64"})


def test_marshall_hand_worked_three_counties():                # test 12
    # y = (10, 30, 60), n = (1000, 2000, 3000):  r = (.010, .015, .020),  m = 100/6000 = 1/60
    # s2 = [1000(1/150)^2 + 2000(1/600)^2 + 3000(1/300)^2] / 6000 = (1/12)/6000
    # A = s2 - m/nbar = (1/72000) - (1/120000) = 1/180000 ;  C_i = A/(A + m/n_i) = (1/4, 2/5, 1/2)
    y, n = np.array([10, 30, 60]), np.array([1000, 2000, 3000])
    m, A = sm.marshall_moments(y, n)
    assert m == pytest.approx(1 / 60) and A == pytest.approx(1 / 180000)
    u = sm.make_units(_cells([("a", 1000, 10, 10), ("b", 2000, 30, 30), ("c", 3000, 60, 60)]))
    out = sm.smooth_global(u, prior="marshall")
    assert out.shrink_C.to_numpy() == pytest.approx([0.25, 0.40, 0.50])
    assert out.theta_hat.to_numpy() == pytest.approx([0.015, 0.016, 1 / 60 + 0.5 * (0.02 - 1 / 60)])
    assert out.theta_hat.to_numpy() == pytest.approx((m + out.shrink_C * (y / n - m)).to_numpy())   # theta = m + C (r - m)


def test_zero_counts_and_unavailable_units():                  # test 13
    u = sm.make_units(_cells([("a", 1000, 0, 0), ("b", 2000, 30, 30), ("c", 3000, 60, 60), ("d", 500, None, None)]))
    for prior in ("marshall", "ml"):
        out = sm.smooth_global(u, prior=prior).set_index("unit")
        assert np.isfinite(out.f).all() and (out.theta_hat > 0).all()
        assert out.loc["d", "imputed"] and out.loc["d", "theta_hat"] == pytest.approx(out.loc["d", "m"])
        assert out.loc["d", "shrink_C"] == 0 and not out.loc["a", "imputed"]


def test_censored_posterior_matches_numerical_integration():
    a, b, n = 2.3, 9000.0, 4000.0
    u = sm.make_units(_cells([("s", n, 1, 4)]))
    got = sm.posterior(u, a, b).iloc[0]
    like = lambda th: stats.poisson.cdf(4, n * th) - stats.poisson.cdf(0, n * th)
    prior = lambda th: stats.gamma.pdf(th, a, scale=1 / b)
    q = lambda g: integrate.quad(g, 0, 0.02, limit=500, epsabs=0, epsrel=1e-11)[0]   # mass sits near 3e-4; [0, inf) fools quad
    Z = q(lambda t: like(t) * prior(t))
    m1 = q(lambda t: t * like(t) * prior(t)) / Z
    m2 = q(lambda t: t * t * like(t) * prior(t)) / Z
    assert got.theta_hat == pytest.approx(m1, rel=1e-6)
    assert got.theta_sd == pytest.approx(math.sqrt(m2 - m1 * m1), rel=1e-5)


def test_censored_mean_lies_between_the_bounds_and_reduces_when_exact():
    a, b, n = 1.5, 20000.0, 6000.0
    pm = lambda lo, hi: sm.posterior(sm.make_units(_cells([("s", n, lo, hi)])), a, b).theta_hat.iloc[0]
    assert pm(0, 0) < pm(1, 1) < pm(1, 4) < pm(4, 4) < pm(5, 5)
    for k in (0, 1, 4, 17):
        assert pm(k, k) == pytest.approx((a + k) / (b + n))    # conjugate closed form


def test_pooled_window_is_exact_not_just_an_interval():
    # three cells, two suppressed with different exposures, one exact: brute-force the mixture over (k1, k2)
    a, b = 1.2, 15000.0
    cells = _cells([("s", 3000, 1, 4), ("s", 7000, 1, 4), ("s", 5000, 6, 6)])
    got = sm.posterior(sm.make_units(cells), a, b).theta_hat.iloc[0]
    N = 15000.0
    num = den = 0.0
    for k1, k2 in itertools.product(range(1, 5), repeat=2):
        K = k1 + k2 + 6
        w = 3000.0**k1 / math.factorial(k1) * 7000.0**k2 / math.factorial(k2) * math.exp(math.lgamma(a + K) - (a + K) * math.log(b + N))
        num += w * (a + K) / (b + N)
        den += w
    assert got == pytest.approx(num / den, rel=1e-10)


def test_ml_recovers_the_prior_under_censoring_where_naive_moments_do_not():
    rng = np.random.default_rng(20261112)
    m_true, a_true = 1.5e-4, 1.2
    n = rng.lognormal(mean=9.5, sigma=1.3, size=3000).round() + 200
    theta = rng.gamma(a_true, m_true / a_true, size=n.size)
    y = rng.poisson(n * theta)
    sup = (y >= 1) & (y <= 4)
    assert 0.2 < sup.mean() < 0.5                              # comparable to the real panel
    cells = _cells([(i, n[i], 1 if sup[i] else y[i], 4 if sup[i] else y[i]) for i in range(n.size)])
    u = sm.make_units(cells)
    m, A, info = sm.fit_prior_ml(u)
    assert info["converged"] and not info["at_bound"]
    assert m == pytest.approx(m_true, rel=0.06) and info["a"] == pytest.approx(a_true, rel=0.15)
    # the censored fit must beat the truth-agnostic alternative of pretending suppressed counts are 2.5
    assert sm.loglik(u, info["a"], info["b"]) >= sm.loglik(u, a_true, a_true / m_true) - 1e-6


def test_local_eb_uses_neighbourhood_means():
    cells = _cells([("a", 5000, 50, 50), ("b", 5000, 55, 55), ("c", 5000, 2, 2), ("d", 5000, 1, 4), ("e", 5000, None, None)])
    u = sm.make_units(cells)
    nb = [np.array([1]), np.array([0]), np.array([3, 4]), np.array([2, 4]), np.array([2, 3])]
    out = sm.smooth_local(u, nb).set_index("unit")
    assert out.loc["a", "m"] == pytest.approx(105 / 10000)     # high cluster
    assert out.loc["c", "m"] < 0.001 and out.loc["a", "m"] > 10 * out.loc["c", "m"]
    assert out.loc["e", "imputed"] and out.loc["e", "theta_hat"] == pytest.approx(out.loc["e", "m"])   # local prior mean
    assert np.isfinite(out.f).all()


def test_local_eb_all_zero_neighbourhood_falls_back_to_global_prior():
    cells = _cells([("a", 5000, 0, 0), ("b", 4000, 0, 0), ("c", 90000, 40, 40), ("d", 80000, 55, 55)])
    u = sm.make_units(cells)
    nb = [np.array([1]), np.array([0]), np.array([3]), np.array([2])]
    out = sm.smooth_local(u, nb).set_index("unit")
    assert out.loc["a", "local_fallback"] and out.loc["b", "local_fallback"] and not out.loc["c", "local_fallback"]
    assert (out.theta_hat > 0).all() and np.isfinite(out.f).all()
    assert out.loc["a", "theta_hat"] < out.loc["a", "m"]          # y = 0 pulls below the prior mean


@pytest.mark.parametrize("method", ["eb_global", "eb_local"])
@pytest.mark.parametrize("window", [1, 3])
@pytest.mark.parametrize("geo", ["national_conus", "state_06"])
def test_smoothed_artifacts(method, window, geo):              # Phase 2 acceptance: no non-finite log theta anywhere
    from tda_panel import config as config_mod
    cfg = config_mod.load()
    f = cfg.data / "derived" / "smoothed" / f"smoothed_{method}_w{window}_{geo}.parquet"
    if not f.exists():
        pytest.skip("run `tda-panel smooth` first")
    d = pd.read_parquet(f)
    v = pd.read_parquet(cfg.data / "derived" / "geo" / geo / "vertices.parquet")
    assert np.isfinite(d.f).all() and (d.theta_hat > 0).all() and (d.theta_sd >= 0).all()
    assert not d.duplicated(["indicator", "year", "fips"]).any()
    assert d.groupby(["indicator", "year"]).fips.nunique().eq(len(v)).all()          # every vertex, every window
    assert set(d.year.unique()) == set(range(2008 + window - 1, 2025))
    assert set(d.obs_status.unique()) <= {"positive", "zero", "suppressed", "not_available"}
    sup = d[d.censored]
    assert (sup.cases_hi > sup.cases_lo).all() and (sup.obs_status == "suppressed").all()
    exact = d[~d.censored & ~d.imputed & (d.smoothing_id == "eb_global")]
    assert np.allclose(exact.theta_hat, exact.m + exact.shrink_C * (exact.raw_rate - exact.m), rtol=1e-8)   # theta = m + C (r - m)
