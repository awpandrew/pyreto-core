"""Tests for the optional R-vine copula engine."""

import numpy as np
import polars as pl
import pytest

import pyreto as pr

pytest.importorskip("pyvinecop", reason="pyvinecop not installed; install with pip install pyreto[vine]")


def correlated_uniforms(n, rho=0.6, seed=42):
    rng = np.random.default_rng(seed)
    cov = np.array(
        [
            [1.0, rho, 0.4],
            [rho, 1.0, 0.3],
            [0.4, 0.3, 1.0],
        ]
    )
    z = rng.multivariate_normal(mean=[0, 0, 0], cov=cov, size=n)
    return pl.DataFrame(rng.uniform(size=(n, 3)), schema=["x", "y", "z"])


def test_vine_fit_basic():
    df = correlated_uniforms(300)
    vine = pr.vine.fit(df, family_set=["gaussian", "gumbel", "t"], method="mle")
    assert vine["n_assets"] == 3
    assert vine["n_trees"] == 2
    assert len(vine["trees"]) == 2
    assert "aic" in vine and "loglik" in vine


def test_vine_simulate_shape():
    df = correlated_uniforms(300)
    vine = pr.vine.fit(df, family_set=["gaussian"], method="mle")
    sim = pr.vine.simulate(vine, n_draws=500, seed=123)
    assert isinstance(sim, np.ndarray)
    assert sim.shape == (500, 3)
    assert np.all((sim >= 0) & (sim <= 1))


def test_reproducibility():
    df = correlated_uniforms(150)
    vine = pr.vine.fit(df, family_set=["gaussian"], method="mle")
    a = pr.vine.simulate(vine, n_draws=200, seed=99)
    b = pr.vine.simulate(vine, n_draws=200, seed=99)
    assert np.array_equal(a, b)


def test_error_on_constant_column():
    df = pl.DataFrame([[1, 2, 3], [1, 2, 3], [1, 2, 3]], schema=["a", "b", "c"])
    with pytest.raises(ValueError, match="constant"):
        pr.vine.fit(df)


def test_error_on_too_few_columns():
    df = pl.DataFrame(np.random.rand(10, 2), schema=["a", "b"])
    with pytest.raises(ValueError, match="at least 3"):
        pr.vine.fit(df)
