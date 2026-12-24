"""Tests for minimalist Monte Carlo engine."""

import pytest
import numpy as np
import polars as pl

from pyreto import mc, student_t, nig


def test_gaussian_copula_three_assets():
    """3-asset Gaussian copula, mean portfolio return ≈ 0."""
    margins = {
        "SPY": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}},
        "TLT": {"type": "student_t", "par": {"df": 5.0, "loc": 0.0, "scale": 0.008}},
        "GLD": {"type": "student_t", "par": {"df": 6.0, "loc": 0.0, "scale": 0.012}},
    }

    returns = mc.simulate("gaussian", margins, n_draws=20_000, seed=42)
    assert isinstance(returns, pl.DataFrame)
    assert returns.shape == (20_000, 3)
    assert list(returns.columns) == ["SPY", "TLT", "GLD"]

    # Equally weighted portfolio
    weights = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0])
    port = mc.simulate_portfolio(weights, returns)
    mean_ret = port.mean()

    assert abs(mean_ret) < 1e-2, f"Mean portfolio return {mean_ret} exceeds tolerance"


def _joint_lower_tail_rate(draws, q=0.05):
    thresholds = np.quantile(draws, q, axis=0)
    return np.mean((draws[:, 0] <= thresholds[0]) & (draws[:, 1] <= thresholds[1]))


def test_t_copula_heavier_joint_tails():
    """t-copula produces more joint lower-tail exceedances than Gaussian."""
    margins = {
        "A": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}},
        "B": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}},
    }
    corr = np.array([[1.0, 0.7], [0.7, 1.0]])
    gauss = mc.simulate(
        "gaussian", margins, n_draws=50_000, seed=123, corr_matrix=corr
    ).to_numpy()
    t_draws = mc.simulate(
        "t", margins, n_draws=50_000, seed=123, corr_matrix=corr, nu=4.0
    ).to_numpy()

    gauss_joint = _joint_lower_tail_rate(gauss)
    t_joint = _joint_lower_tail_rate(t_draws)
    assert t_joint > gauss_joint + 0.002, (
        f"t-copula joint tail rate {t_joint:.4f} should exceed "
        f"Gaussian {gauss_joint:.4f}"
    )


def test_t_copula_single_asset_marginal_unchanged():
    """A one-asset t-copula has the same marginal as a Gaussian one."""
    margins = {
        "SPY": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}}
    }
    gauss = mc.simulate("gaussian", margins, n_draws=20_000, seed=123)
    t_draws = mc.simulate("t", margins, n_draws=20_000, seed=123, nu=5.0)

    assert np.isclose(
        gauss["SPY"].std(), t_draws["SPY"].std(), rtol=0.05
    )
    assert np.isclose(
        gauss["SPY"].mean(), t_draws["SPY"].mean(), atol=5e-4
    )


def test_reproducibility():
    """Same seed → identical draws."""
    margins = {
        "SPY": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}}
    }

    r1 = mc.simulate("gaussian", margins, n_draws=10_000, seed=42)
    r2 = mc.simulate("gaussian", margins, n_draws=10_000, seed=42)

    assert (r1["SPY"] == r2["SPY"]).all(), "Same seed must give identical draws"


def test_simulate_portfolio_shape():
    """Portfolio shape and weight validation."""
    margins = {
        "A": {"type": "student_t", "par": {"df": 5.0, "loc": 0.0, "scale": 0.02}},
        "B": {"type": "student_t", "par": {"df": 5.0, "loc": 0.0, "scale": 0.02}},
    }

    returns = mc.simulate("gaussian", margins, n_draws=1_000, seed=1)
    weights = np.array([0.6, 0.4])

    port = mc.simulate_portfolio(weights, returns)
    assert isinstance(port, pl.Series)
    assert len(port) == 1_000
    assert port.name == "portfolio_return"


def test_nig_margins():
    """NIG margins work in simulation."""
    rng = np.random.default_rng(7)
    syn = rng.standard_t(4, size=2000) * 0.01
    par = nig.fit(syn)

    margins = {"asset1": {"type": "nig", "par": par}}
    draws = mc.simulate("gaussian", margins, n_draws=5_000, seed=77)

    assert draws.shape == (5_000, 1)
    assert not draws["asset1"].is_null().any()
    assert draws["asset1"].std() > 0


def test_negative_weights_raise():
    """Negative weights are rejected."""
    margins = {"A": {"type": "student_t", "par": {"df": 5.0, "loc": 0, "scale": 0.02}}}
    returns = mc.simulate("gaussian", margins, n_draws=100, seed=1)

    try:
        mc.simulate_portfolio(np.array([-0.5, 1.5]), returns)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "non-negative" in str(e)


def test_weights_must_sum_to_one():
    """Weights not summing to 1 are rejected."""
    margins = {"A": {"type": "student_t", "par": {"df": 5.0, "loc": 0, "scale": 0.02}}}
    returns = mc.simulate("gaussian", margins, n_draws=100, seed=1)

    with pytest.raises(ValueError, match="sum to 1"):
        mc.simulate_portfolio(np.array([0.5]), returns)


@pytest.mark.parametrize(
    ("corr_matrix", "message"),
    [
        (np.array([[1.0, 0.2], [0.3, 1.0]]), "symmetric"),
        (np.array([[1.2, 0.2], [0.2, 1.0]]), "ones on the diagonal"),
        (np.array([[1.0, np.nan], [np.nan, 1.0]]), "finite"),
        (np.array([[1.0, 1.5], [1.5, 1.0]]), "positive semi-definite"),
    ],
)
def test_corr_matrix_validation(corr_matrix, message):
    """Invalid correlation matrices are rejected clearly."""
    margins = {
        "A": {"type": "student_t", "par": {"df": 5.0, "loc": 0.0, "scale": 0.02}},
        "B": {"type": "student_t", "par": {"df": 5.0, "loc": 0.0, "scale": 0.02}},
    }

    with pytest.raises(ValueError, match=message):
        mc.simulate("gaussian", margins, n_draws=100, seed=1, corr_matrix=corr_matrix)


def test_single_asset_portfolio():
    """Single asset portfolio returns identical to asset."""
    margins = {
        "ONLY": {"type": "student_t", "par": {"df": 5.0, "loc": 0, "scale": 0.02}}
    }

    returns = mc.simulate("gaussian", margins, n_draws=1_000, seed=99)
    port = mc.simulate_portfolio(np.array([1.0]), returns)

    assert (port == returns["ONLY"]).all()


def test_es_decomp_euler_components():
    """Weighted tail means sum to portfolio ES for a linear portfolio."""
    rng = np.random.default_rng(0)
    assets = rng.normal(0.0, 0.01, size=(200, 3))
    weights = np.array([0.5, 0.3, 0.2])
    portfolio = assets @ weights

    res = mc.es_decomp(portfolio, assets, alpha=0.10, weights=weights)

    assert res["tail_assets"].sum() == 20
    assert np.isclose(res["es_total"], np.mean(portfolio[res["tail_assets"]]))
    assert np.allclose(
        res["component_contrib"],
        weights * assets[res["tail_assets"]].mean(axis=0),
    )
    assert np.isclose(res["component_contrib"].sum(), res["es_total"])
    assert np.isclose(res["pct_contrib"].sum(), 1.0)


def test_es_decomp_exact_tail_with_ties():
    """Tied portfolio returns do not inflate the tail beyond ceil(alpha * n)."""
    assets = np.array([[0.01], [-0.02], [-0.02], [0.03]])
    portfolio = assets[:, 0]

    res = mc.es_decomp(portfolio, assets, alpha=0.25)

    assert res["tail_assets"].sum() == 1
    assert res["es_total"] == pytest.approx(-0.02)
    assert res["marginal_contrib"][0] == pytest.approx(-0.02)


def test_es_decomp_validates_alpha():
    assets = np.array([[0.01], [-0.02]])
    with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
        mc.es_decomp(assets[:, 0], assets, alpha=0.0)


def test_gpd_margin_simulates():
    """GPD margins are supported and stay on their support."""
    margins = {
        "X": {"type": "gpd", "par": {"c": 0.1, "loc": 0.0, "scale": 1.0}}
    }
    draws = mc.simulate("gaussian", margins, n_draws=1_000, seed=5)
    values = draws["X"].to_numpy()
    assert values.shape == (1_000,)
    assert np.isfinite(values).all()
    assert values.min() >= 0.0


@pytest.mark.parametrize(
    ("margin", "message"),
    [
        ({"type": "cauchy", "par": {}}, "unknown margin type"),
        ({"par": {}}, "unknown margin type"),
        ({"type": "student_t"}, "missing 'par' dict"),
        ({"type": "student_t", "par": {"df": 4.0, "loc": 0.0}}, "missing required parameter"),
        ({"type": "student_t", "par": {"df": "bad", "loc": 0.0, "scale": 1.0}}, "must be numeric"),
        ({"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": float("nan")}}, "must be finite"),
        ({"type": "student_t", "par": {"df": 0.0, "loc": 0.0, "scale": 1.0}}, "df must be positive"),
        ({"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.0}}, "scale must be positive"),
        ({"type": "nig", "par": {"alpha": 1.0, "beta": 1.0, "delta": 1.0, "mu": 0.0}}, "abs\(beta\) must be less than alpha"),
        ({"type": "alpha_stable", "par": {"alpha": 0.0, "beta": 0.0, "c": 1.0, "mu": 0.0}}, "alpha must be in \(0, 2\]"),
        ({"type": "gpd", "par": {"c": 0.1, "loc": 0.0, "scale": 0.0}}, "scale must be positive"),
    ],
)
def test_invalid_margin_validation(margin, message):
    """Invalid margin dictionaries fail clearly before simulation."""
    with pytest.raises(ValueError, match=message):
        mc.simulate("gaussian", {"A": margin}, n_draws=10, seed=1)
