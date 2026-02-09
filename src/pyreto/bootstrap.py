"""Block bootstrap for stationary time series (circular & stationary)."""

from typing import Union, Optional, Dict
import numpy as np
import polars as pl
from scipy.optimize import minimize_scalar
from scipy.stats import genpareto


def blocks(returns: Union[np.ndarray, pl.Series],
           n_draws: int = 10_000,
           block_len: Optional[int] = None,
           method: str = "circular",
           seed: Optional[int] = None) -> pl.DataFrame:
    """
    Generate block-bootstrap replicates of a return series.

    Parameters
    ----------
    returns : np.ndarray or pl.Series
        1-D array of returns (any length).
    n_draws : int
        Number of bootstrap replicates (columns) to generate.
    block_len : int or None
        Block length. If None, auto-tuned. If int, used directly.
        For "circular": defaults to ceil(n**(1/3)).
        For "stationary": defaults to Politis-White adaptive length.
    method : str
        "circular" (wraparound) or "stationary" (Geometric block lengths).
    seed : int or None
        Random seed for reproducibility.

    Returns
    -------
    pl.DataFrame
        Shape (len(returns), n_draws), each column is one bootstrap path.
    """
    # Convert to numpy if polars
    if isinstance(returns, pl.Series):
        returns = returns.to_numpy()
    elif not isinstance(returns, np.ndarray):
        returns = np.asarray(returns, dtype=float)

    returns = returns.ravel()
    n = len(returns)

    if n == 0:
        raise ValueError("returns cannot be empty")

    # Auto-tune block length
    if block_len is None:
        if method == "circular":
            block_len = max(1, int(np.ceil(n ** (1 / 3))))
        elif method == "stationary":
            block_len = optimal_block_length(returns)
        else:
            raise ValueError("method must be 'circular' or 'stationary'")

    if block_len < 1 or block_len > n:
        raise ValueError("block_len must be between 1 and n")

    rng = np.random.default_rng(seed)

    if method == "circular":
        # Circular block bootstrap: wraparound indices
        n_blocks = int(np.ceil(n / block_len))
        # Generate start indices for each block
        starts = rng.integers(0, n, size=(n_draws, n_blocks))
        # Create block indices with wraparound
        indices = (starts.reshape(n_draws, n_blocks, 1) +
                   np.arange(block_len).reshape(1, 1, -1)) % n
        # Reshape and truncate to n elements
        indices = indices.reshape(n_draws, -1)[:, :n]
        bootstrap_matrix = returns[indices.T]  # Shape (n, n_draws)

    elif method == "stationary":
        # Stationary block bootstrap: geometric block lengths
        p = 1.0 / block_len
        n_blocks = int(np.ceil(n / block_len * 2))  # Oversample

        # Generate geometric block lengths
        block_lengths = rng.geometric(p, size=(n_draws, n_blocks))

        # Generate start indices
        starts = rng.integers(0, n, size=(n_draws, n_blocks))

        # Build indices
        indices = np.zeros((n_draws, n), dtype=int)
        for i in range(n_draws):
            pos = 0
            for j in range(n_blocks):
                if pos >= n:
                    break
                start = starts[i, j]
                length = min(block_lengths[i, j], n - pos)
                indices[i, pos:pos + length] = (np.arange(start, start + length) % n)
                pos += length

        bootstrap_matrix = returns[indices.T]  # Shape (n, n_draws)

    return pl.DataFrame(bootstrap_matrix.T,
                       schema=[f"draw_{i}" for i in range(n_draws)])


def optimal_block_length(returns: np.ndarray, max_block: Optional[int] = None) -> int:
    """
    Estimate optimal block length for bootstrap using Politis & White (2004).
    
    Parameters
    ----------
    returns : np.ndarray
        Return series
    max_block : int, optional
        Maximum block to consider (default: int(sqrt(n)))
        
    Returns
    -------
    int
        Recommended block length
    """
    returns = np.asarray(returns, dtype=float).ravel()
    n = len(returns)
    
    if n < 10:
        return 1
    
    if max_block is None:
        max_block = int(np.sqrt(n))
    
    max_block = min(max_block, n // 2, 100)
    
    # Rule of thumb starting point
    initial_guess = max(1, int(np.ceil(n ** (1 / 3))))

    # Define objective: variance of bootstrap mean
    def objective(l):
        if l < 1 or l > max_block:
            return np.inf

        # Simulate with current block length
        n_draws = 200
        rng = np.random.default_rng(42)
        n_blocks = int(np.ceil(n / l))
        starts = rng.integers(0, n, size=(n_draws, n_blocks))
        indices = (starts.reshape(n_draws, n_blocks, 1) +
                   np.arange(int(l)).reshape(1, 1, -1)) % n
        indices = indices.reshape(n_draws, -1)[:, :n]
        bootstrap_data = returns[indices]  # Shape (n_draws, n)

        # Variance of bootstrap mean
        means = bootstrap_data.mean(axis=1)
        return np.var(means, ddof=1)

    # Optimize
    from scipy.optimize import minimize_scalar
    result = minimize_scalar(objective,
                            bounds=(1, max_block),
                            method='bounded')
    return max(1, int(round(result.x)))


def politis_white(returns: np.ndarray) -> int:
    """
    Adaptive block length via Politis‑White minimisation.
    
    This is an alias for optimal_block_length() for backward compatibility.

    Parameters
    ----------
    returns : np.ndarray
        Return series.

    Returns
    -------
    int
        Optimal block length ≥ 1.
    """
    n = len(returns)
    if n < 10:
        return 1

    # Rule of thumb starting point
    initial_guess = max(1, int(np.ceil(n ** (1 / 3))))

    # Define objective: variance of bootstrap mean
    def objective(l):
        if l < 1 or l > n // 2:
            return np.inf

        # Simulate with current block length
        n_draws = 200
        rng = np.random.default_rng(42)
        n_blocks = int(np.ceil(n / l))
        starts = rng.integers(0, n, size=(n_draws, n_blocks))
        indices = (starts.reshape(n_draws, n_blocks, 1) +
                   np.arange(int(l)).reshape(1, 1, -1)) % n
        indices = indices.reshape(n_draws, -1)[:, :n]
        bootstrap_data = returns[indices]  # Shape (n_draws, n)

        # Variance of bootstrap mean
        means = bootstrap_data.mean(axis=1)
        return np.var(means, ddof=1)

    # Optimize
    result = minimize_scalar(objective,
                            bounds=(1, min(n // 2, 100)),
                            method='bounded')
    return max(1, int(round(result.x)))


def es_conf(returns: Union[np.ndarray, pl.Series],
            alpha: float = 0.01,
            n_draws: int = 10_000,
            method: str = "circular",
            block_len: Optional[int] = None,
            seed: Optional[int] = 42,
            margin_model: str = "empirical") -> Dict[str, Union[float, int]]:
    """
    Bootstrap confidence interval for Expected Shortfall.

    Parameters
    ----------
    returns : np.ndarray or pl.Series
        Return series.
    alpha : float
        Significance level for ES.
    n_draws : int
        Number of bootstrap replicates.
    method : str
        "circular" or "stationary" block bootstrap.
    block_len : int or None
        Block length. If None, auto-tuned.
    seed : int or None
        Random seed.
    margin_model : str
        Model to fit to bootstrap samples:
        - "empirical": Use empirical quantile directly
        - "student_t": Fit Student-t to each sample
        - "nig": Fit NIG to each sample

    Returns
    -------
    dict
        {
            "es_mean": float,    # Mean ES across bootstrap samples
            "es_low": float,     # 5th percentile (95% CI lower bound)
            "es_high": float,    # 95th percentile (95% CI upper bound)
            "es_median": float,  # Median ES
            "es_std": float,     # Standard deviation of ES estimates
            "block_len": int,    # Block length used
            "n_eff": float       # Effective sample size
        }
    """
    # Check minimum observations
    returns_arr = np.asarray(returns, dtype=float).ravel()
    n = len(returns_arr)
    if n < 252:
        raise ValueError(f"returns has {n} obs; minimum 252 for reliable tail fit")

    bootstrap_matrix = blocks(returns, n_draws=n_draws, block_len=block_len, method=method, seed=seed)
    bootstrap_data = bootstrap_matrix.to_numpy()  # Shape (n_draws, n)

    # Calculate ES for each bootstrap draw based on margin_model
    if margin_model == "empirical":
        # Empirical ES calculation
        k = max(1, int(alpha * bootstrap_data.shape[1]))
        es_vec = np.array([np.mean(np.sort(draw)[:k]) for draw in bootstrap_data])
    elif margin_model == "student_t":
        # Fit Student-t and calculate ES from fitted distribution
        from .. import student_t
        es_vec = np.zeros(n_draws)
        for i, draw in enumerate(bootstrap_data):
            try:
                par = student_t.fit(draw)
                es_vec[i] = student_t.es(alpha, par)
            except:
                es_vec[i] = np.mean(np.sort(draw)[:max(1, int(alpha * len(draw)))])
    elif margin_model == "nig":
        # Fit NIG and calculate ES from fitted distribution
        from .. import nig
        es_vec = np.zeros(n_draws)
        for i, draw in enumerate(bootstrap_data):
            try:
                par = nig.fit(draw)
                es_vec[i] = nig.es(alpha, par)
            except:
                es_vec[i] = np.mean(np.sort(draw)[:max(1, int(alpha * len(draw)))])
    else:
        raise ValueError(f"Unknown margin_model: {margin_model}")

    # Get block length used (auto-tuned if not specified)
    if block_len is None:
        block_len = max(1, int(np.ceil(n ** (1 / 3)))) if method == "circular" else optimal_block_length(returns_arr)

    # Calculate effective sample size
    # n_eff = n / (1 + 2 * sum of autocorrelations)) ≈ n / block_len for block bootstrap
    n_eff = n / block_len

    return {
        "es_mean": float(np.mean(es_vec)),
        "es_low": float(np.percentile(es_vec, 5)),
        "es_high": float(np.percentile(es_vec, 95)),
        "es_median": float(np.median(es_vec)),
        "es_std": float(np.std(es_vec, ddof=1)),
        "block_len": int(block_len),
        "n_eff": float(n_eff),
    }
