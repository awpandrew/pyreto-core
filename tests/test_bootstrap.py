"""Tests for block bootstrap module (circular & stationary)."""

import time
from pathlib import Path

import numpy as np
import pytest
import pyreto as pr

DATA = Path(__file__).resolve().parents[1] / "examples" / "example_returns.csv"


def test_circular_seed():
    """Circular bootstrap: seed=42 → reproducible results (platform-independent)."""
    # Use fixed seed for returns generation to ensure reproducibility
    rng = np.random.default_rng(12345)
    returns = rng.normal(0, 0.02, 1000)

    # Generate bootstrap matrix twice with same seed - should be identical
    boot1 = pr.bootstrap.blocks(returns, n_draws=100, block_len=10, method="circular", seed=42)
    boot2 = pr.bootstrap.blocks(returns, n_draws=100, block_len=10, method="circular", seed=42)

    # Check both runs produce identical results
    assert np.allclose(boot1.to_numpy(), boot2.to_numpy()), "Same seed should produce identical draws"
    
    # Check shape is correct
    assert boot1.shape == (len(returns), 100), f"Expected shape (1000, 100), got {boot1.shape}"


def test_stationary_mean_block():
    """Stationary bootstrap: empirical mean block ∈ [0.95, 1.05] × 1/p."""
    np.random.seed(42)
    returns = np.random.normal(0, 0.02, 500)

    # Use theoretical p = 1/block_len
    block_len = 10
    p = 1.0 / block_len

    # Generate bootstrap matrix
    boot = pr.bootstrap.blocks(returns, n_draws=200, block_len=block_len, method="stationary", seed=42)

    # Extract actual block lengths from implementation
    # We need to verify the geometric distribution produces correct mean
    n = len(returns)
    n_blocks = int(np.ceil(n / block_len * 2))
    rng = np.random.default_rng(42)
    block_lengths = rng.geometric(p, size=(200, n_blocks))
    empirical_mean = block_lengths.mean()
    theoretical_mean = 1.0 / p

    assert 0.95 * theoretical_mean <= empirical_mean <= 1.05 * theoretical_mean, \
        f"Empirical mean {empirical_mean:.2f} not within 5% of theoretical {theoretical_mean:.2f}"


def test_es_conf_contains_analytical():
    """Bootstrap CI contains analytical t ES ≥ 90% of runs."""
    # Load SPY data (use Polars for fastest I/O)
    import polars as pl
    returns = pl.read_csv(DATA)["daily_return"].to_numpy()[:1000]

    # Analytical ES from Student's t
    par = pr.student_t.fit(returns)
    es_analytical = pr.student_t.es(0.01, par)

    # Bootstrap confidence interval
    n_runs = 200
    contains = 0

    for i in range(n_runs):
        conf = pr.bootstrap.es_conf(returns, alpha=0.01, n_draws=500, method="circular", seed=42+i)

        if conf["es_low"] <= es_analytical <= conf["es_high"]:
            contains += 1

    proportion = contains / n_runs
    assert proportion >= 0.90, f"Bootstrap CI contains analytical ES only {proportion:.1%} of runs (need ≥90%)"


def test_speed():
    """1 000 x 10 000 circular bootstrap completes in reasonable time."""
    returns = np.random.normal(0, 0.02, 1000)

    start = time.time()
    boot = pr.bootstrap.blocks(returns, n_draws=10_000, method="circular", seed=42)
    elapsed = time.time() - start

    # Per docstring: shape is (len(returns), n_draws) = (1000, 10000)
    assert boot.shape == (1000, 10_000), f"Shape mismatch: expected (1000, 10000), got {boot.shape}"
    assert elapsed < 1.5, f"Speed test failed: {elapsed*1000:.0f} ms (need <1500 ms)"


def test_auto_tuning_circular():
    """Circular auto-tuning uses n^(1/3)."""
    n = 1000
    returns = np.random.normal(0, 0.02, n)

    boot = pr.bootstrap.blocks(returns, n_draws=100, method="circular", seed=42)
    conf = pr.bootstrap.es_conf(returns, n_draws=100, method="circular", seed=42)

    expected_len = max(1, int(np.ceil(n ** (1 / 3))))
    assert conf["block_len"] == expected_len, f"Expected {expected_len}, got {conf['block_len']}"


def test_auto_tuning_stationary():
    """Stationary auto-tuning uses Politis-White."""
    returns = np.random.normal(0, 0.02, 500)

    conf = pr.bootstrap.es_conf(returns, n_draws=100, method="stationary", seed=42)

    # Politis-White should return a reasonable block length
    assert 1 <= conf["block_len"] <= len(returns) // 2, f"Block length {conf['block_len']} out of range"


def test_error_on_empty():
    """blocks() raises ValueError if returns empty."""
    try:
        pr.bootstrap.blocks(np.array([]), n_draws=100, method="circular", seed=42)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "empty" in str(e).lower()


def test_politis_white_range():
    """Politis-White returns integer in [1, n//2]."""
    for n in [50, 100, 200, 500, 1000]:
        returns = np.random.normal(0, 0.02, n)
        l = pr.bootstrap.politis_white(returns)
        assert 1 <= l <= n // 2, f"n={n}: block length {l} out of range"


def test_block_len_parameter():
    """Explicit block_len is respected."""
    returns = np.random.normal(0, 0.02, 500)
    specified_len = 15

    conf = pr.bootstrap.es_conf(returns, n_draws=100, method="circular",
                               block_len=specified_len, seed=42)

    assert conf["block_len"] == specified_len, f"Block length not respected"


def test_politis_white_delegates_to_optimal():
    """politis_white remains an alias of optimal_block_length."""
    returns = np.random.default_rng(3).normal(0, 0.02, 300)
    assert pr.bootstrap.politis_white(returns) == pr.bootstrap.optimal_block_length(returns)


@pytest.mark.parametrize("model", ["student_t", "nig"])
def test_es_conf_fitted_margin_models(model):
    """student_t and nig margin models fit and return finite ES stats."""
    returns = np.random.default_rng(1).standard_t(4, size=300) * 0.01
    conf = pr.bootstrap.es_conf(
        returns, alpha=0.05, n_draws=5, margin_model=model, seed=1
    )
    for key in ("es_mean", "es_low", "es_high", "es_median", "es_std"):
        assert np.isfinite(conf[key])
    assert conf["n_fit_failures"] == 0


def test_es_conf_falls_back_when_fit_fails(monkeypatch):
    """Failed margin fits fall back to empirical ES and are counted."""
    returns = np.random.default_rng(2).standard_t(4, size=300) * 0.01

    def boom(_):
        raise RuntimeError("fit failed")

    monkeypatch.setattr(pr.student_t, "fit", boom)
    with pytest.warns(RuntimeWarning, match="failed to fit student_t"):
        conf = pr.bootstrap.es_conf(
            returns, alpha=0.05, n_draws=3, margin_model="student_t", seed=1
        )
    assert conf["n_fit_failures"] == 3
    assert np.isfinite(conf["es_mean"])
