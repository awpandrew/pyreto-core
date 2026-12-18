"""Numerical correctness tests for the distribution modules."""

import numpy as np
import pytest

import pyreto as pr


def sample_returns(seed=42, size=400):
    rng = np.random.default_rng(seed)
    base = rng.normal(0, 0.02, size)
    extreme = rng.random(size) < 0.03
    base[extreme] = rng.choice([-1.0, 1.0], size=extreme.sum()) * rng.uniform(0.04, 0.12, extreme.sum())
    return base


def test_student_t_math():
    returns = sample_returns()
    par = pr.student_t.fit(returns)
    assert par["df"] > 0 and par["scale"] > 0
    assert pr.student_t.pdf(0.0, {"df": 5.0, "loc": 0.0, "scale": 1.0}) > 0
    for level in (0.1, 0.05, 0.01):
        var = pr.student_t.var(level, par)
        es = pr.student_t.es(level, par)
        assert np.isfinite(var) and np.isfinite(es)
        assert es <= var
    q = 0.2
    x = pr.student_t.ppf(q, par)
    assert np.isclose(pr.student_t.cdf(x, par), q, rtol=1e-5)


def test_nig_math():
    returns = sample_returns()
    par = pr.nig.fit(returns)
    assert par["alpha"] > 0 and par["delta"] > 0
    assert abs(par["beta"]) < par["alpha"]
    assert np.isclose(par["gamma"], np.sqrt(par["alpha"] ** 2 - par["beta"] ** 2))
    for level in (0.1, 0.05):
        var = pr.nig.var(level, par)
        es = pr.nig.es(level, par)
        assert np.isfinite(var) and np.isfinite(es)
        assert es <= var
    q = 0.25
    x = pr.nig.ppf(q, par)
    assert np.isclose(pr.nig.cdf(x, par)[0], q, rtol=1e-5)

    known = {"alpha": 2.0, "beta": 0.1, "delta": 1.0, "mu": 0.0, "gamma": 1.995}
    assert 0 < pr.nig.cdf(0.0, known)[0] < 1
    assert pr.nig.pdf(0.0, known)[0] > 0


def test_alpha_stable_math():
    par = {"alpha": 1.8, "beta": 0.0, "c": 1.0, "mu": 0.0}
    pdf = pr.alpha_stable.pdf([-2, -1, 0, 1, 2], par)
    cdf = pr.alpha_stable.cdf([-2, -1, 0, 1, 2], par)
    assert np.all(np.isfinite(pdf)) and np.all(pdf > 0)
    assert np.all(np.diff(cdf) > 0)
    assert np.all((cdf >= 0) & (cdf <= 1))
    assert np.isclose(cdf[2], 0.5, atol=1e-3)

    q = 0.1
    x = pr.alpha_stable.ppf(q, par)
    assert np.isclose(pr.alpha_stable.cdf(x, par)[0], q, rtol=1e-4)

    var = pr.alpha_stable.var(0.05, par)
    es = pr.alpha_stable.es(0.05, par)
    assert np.isfinite(var) and np.isfinite(es)
    assert es <= var

    fitted = pr.alpha_stable.fit(sample_returns())
    assert 0.1 < fitted["alpha"] <= 2.0
    assert -1 <= fitted["beta"] <= 1
    assert fitted["c"] > 0
    assert np.isfinite(pr.alpha_stable.var(0.1, fitted))


def test_alpha_stable_es_requires_finite_mean():
    cauchy = {"alpha": 1.0, "beta": 0.0, "c": 1.0, "mu": 0.0}
    with pytest.raises(ValueError, match="stability alpha > 1"):
        pr.alpha_stable.es(0.05, cauchy)


def test_gpd_math():
    rng = np.random.default_rng(42)
    returns = -rng.exponential(0.02, 500)
    par = pr.gpd.fit(returns)
    assert par["scale"] > 0
    for level in (0.1, 0.05):
        var = pr.gpd.var(level, par)
        es = pr.gpd.es(level, par)
        assert np.isfinite(var) and np.isfinite(es)
        assert es <= var
    q = 0.25
    x = pr.gpd.ppf(q, par)
    assert np.isclose(pr.gpd.cdf(x, par)[0], q, rtol=1e-5)
