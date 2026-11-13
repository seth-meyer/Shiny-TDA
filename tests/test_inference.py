"""Event-study regression and wild cluster bootstrap (inference.py), and the parametric bootstrap's building blocks.

# R: the oracle for `fit` is lm(y ~ x + factor(pair_id) + factor(year)); for the bootstrap, fwildclusterboot::boottest().
"""
import numpy as np
import pandas as pd
import pytest

from tda_panel import bootstrap as bs
from tda_panel import inference as inf


def panel(P=60, years=range(2012, 2025), effect=0.0, seed=0, G=20):
    """Balanced pair panel, 2020 absent, a third of the pairs treated, clusters of 3 pairs, cluster-level shocks."""
    rng = np.random.default_rng(seed)
    yrs = [y for y in years if y != 2020]
    d = pd.DataFrame([(f"p{i:03d}", y) for i in range(P) for y in yrs], columns=["pair_id", "year"])
    i = d.pair_id.str[1:].astype(int)
    d["event_time"] = d.year - 2020
    d["treat_diff"] = (i % 3 == 0).astype(int)
    d["state_fips_peak"] = (i % G).astype(str).str.zfill(2)
    shock = rng.normal(0, 0.3, size=(G, len(yrs)))
    d["y"] = (rng.normal(0, 1, P)[i] + 0.1 * (d.year - 2012) + shock[i % G, d.year.map({y: j for j, y in enumerate(yrs)})]
              + rng.normal(0, 0.2, len(d)) + effect * d.treat_diff * (d.year > 2020))
    return d


def test_fit_equals_dummy_variable_ols():
    d = panel(effect=-0.5)
    m = inf.fit(d, "y")
    assert m.ks == [k for k in sorted(d.event_time.unique()) if k != inf.REF] and -1 not in m.ks and 0 not in m.ks
    X = np.column_stack([((d.event_time == k) * d.treat_diff).to_numpy(float) for k in m.ks]
                        + [pd.get_dummies(d.pair_id).to_numpy(float), pd.get_dummies(d.year).to_numpy(float)[:, 1:]])
    beta = np.linalg.lstsq(X, d.y.to_numpy(), rcond=None)[0][:len(m.ks)]
    assert np.allclose(m.beta, beta, atol=1e-10)
    post = [j for j, k in enumerate(m.ks) if k > 0]
    assert m.beta[post].mean() == pytest.approx(-0.5, abs=0.25)                 # the planted effect, with its sign
    assert np.allclose(m.V, m.V.T) and (np.diag(m.V) > 0).all()
    assert np.allclose(inf.within(inf.within(m.X)), m.X)                        # the within transformation is a projection
    row_order = inf.fit(d.sample(frac=1, random_state=1), "y")
    assert np.allclose(row_order.beta, m.beta) and np.allclose(row_order.V, m.V)
    with pytest.raises(ValueError):
        inf.fit(d.iloc[1:], "y")                                                # unbalanced


def test_wild_bootstrap_detects_an_effect_and_not_its_absence():
    post = lambda m: [j for j, k in enumerate(m.ks) if k > 0]
    pre = lambda m: [j for j, k in enumerate(m.ks) if k < inf.REF]
    m1 = inf.fit(panel(effect=-0.6, seed=1), "y")
    r1 = inf.wild_test(m1, post(m1), B=499, seed=3)
    assert r1["p_wild"] < 0.02 and r1["p_analytic"] < 0.02 and r1["df1"] == len(post(m1)) and r1["df2"] == m1.G - 1
    assert inf.wild_test(m1, pre(m1), B=499, seed=3)["p_wild"] > 0.05           # no pre-trend was planted
    assert inf.wild_test(m1, post(m1), B=499, seed=3) == r1                     # seeded: reproducible
    ps = [inf.wild_test(m, post(m), B=199, seed=s)["p_wild"] for s, m in ((s, inf.fit(panel(seed=10 + s), "y")) for s in range(20))]
    assert np.mean(np.array(ps) < 0.05) <= 0.2 and 0.2 < np.mean(ps) < 0.8      # under the null the p-values are spread out, not piled at 0
    single = inf.wild_test(m1, [post(m1)[0]], B=199, seed=3)
    assert single["stat"] == pytest.approx((m1.beta[post(m1)[0]] / m1.se[post(m1)[0]]) ** 2)   # one restriction: F = t^2


def test_check_against_r_flags_differences():
    co = pd.DataFrame({"spec": "main", "event_time": [-2, 1], "estimate": [0.1, -0.2], "se": [0.05, 0.05]})
    assert inf.check_against_r(co, co.copy()).max_abs_diff.iloc[0] == 0
    with pytest.raises(AssertionError):
        inf.check_against_r(co, co.assign(estimate=[0.1, -0.21]))
    with pytest.raises(AssertionError):
        inf.check_against_r(co, co.assign(se=0.06))
    with pytest.raises(AssertionError):
        inf.check_against_r(co, co.iloc[:1])


def test_python_regression_reproduces_the_stored_fixest_output():
    from tda_panel import config as cfg_mod
    cfg = cfg_mod.load()
    f = cfg.data / "derived" / "event_study" / "event_study_coefs_national_conus_w1.parquet"
    if not f.exists():
        pytest.skip("run Rscript r/event_study_fixed_pairs.R first")
    d = inf.load_panel(cfg, "national_conus", 1)
    co = pd.concat([pd.DataFrame({"spec": n, "event_time": m.ks, "estimate": m.beta, "se": m.se})
                    for n, m in ((n, inf.fit(s, y)) for n, (y, s, _) in inf.specs(d).items())], ignore_index=True)
    r = pd.read_parquet(f)
    out = inf.check_against_r(co[co.spec.isin(r.spec.unique())], r)             # coefficients to 1e-8, standard errors to 1e-6
    assert len(out) >= 7


def test_bootstrap_draws_follow_the_publication_rule():
    cells = pd.DataFrame({"unit": list("abcde"), "place": list("abcde"), "year": 2019, "n": [1e3, 1e4, 1e5, 1e6, 1e4],
                          "lo": pd.array([0, 1, 20, 200, pd.NA], dtype="Int64"), "hi": pd.array([0, 4, 20, 200, pd.NA], dtype="Int64")})
    theta = np.array([2e-4, 2e-4, 2e-4, 2e-4, 2e-4])                              # means 0.2, 2, 20, 200
    seen = set()
    for s in range(200):
        star = bs.draw_cells(cells, theta, np.random.default_rng(s), (1, 4))
        assert star.lo.isna().tolist() == [False, False, False, False, True] and star.hi.isna().iloc[4]   # unavailable stays unavailable
        lo, hi = star.lo.iloc[:4].to_numpy(int), star.hi.iloc[:4].to_numpy(int)
        cens = lo != hi
        assert ((lo[cens] == 1) & (hi[cens] == 4)).all() and not np.isin(lo[~cens], [1, 2, 3, 4]).any()   # 1-4 is never published
        seen |= {("cens" if c else "exact") for c in cens}
    assert seen == {"cens", "exact"}
    a = bs.draw_cells(cells, theta, np.random.default_rng(7), (1, 4))
    b = bs.draw_cells(cells, theta, np.random.default_rng(7), (1, 4))
    assert a.lo.tolist()[:4] == b.lo.tolist()[:4]


def test_h0_points_are_centered_superlevel_and_buffer_free():
    f = np.array([5.0, 1.0, 3.0, 0.5, 4.0])                                     # path: peaks 0, 2, 4; vertex 4 is buffer
    e = np.array([[0, 1], [1, 2], [2, 3], [3, 4]])
    core = np.array([True, True, True, True, False])
    pts, ess, col_of, ess_peaks = bs.h0_points(f, e, core)
    med = np.median(f[core])                                                    # 2.0
    assert pts.tolist() == [[3.0 - med, 1.0 - med]] and (pts[:, 0] >= pts[:, 1]).all()   # (birth, death), birth >= death
    assert ess == 5.0 - med and col_of == {2: 1, 4: 3} and ess_peaks == {0}
    pts2, ess2, _, _ = bs.h0_points(f + 3.0, e, core)
    assert np.allclose(pts2, pts) and ess2 == pytest.approx(ess)                # a common shift changes nothing after centering
