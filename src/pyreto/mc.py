"""Minimal Monte Carlo engine (CPU-only, single-threaded)."""

from typing import Dict, Literal, Optional
import numpy as np
import polars as pl
from scipy import stats

from . import student_t, nig, alpha_stable, gpd


_MARGINAL_INVERTERS = {
    "student_t": student_t.ppf,
    "nig": nig.ppf,
    "alpha_stable": alpha_stable.ppf,
    "gpd": gpd.ppf,
}

_MARGIN_PARAMS = {
    "student_t": ("df", "loc", "scale"),
    "nig": ("alpha", "beta", "delta", "mu"),
    "alpha_stable": ("alpha", "beta", "c", "mu"),
    "gpd": ("c", "loc", "scale"),
}


def _validate_margin(asset, margin):
    """Validate a margin specification and return (type, params)."""
    if not isinstance(margin, dict):
        raise ValueError(f"margin for '{asset}' must be a dict")
    mtype = margin.get("type")
    if mtype not in _MARGINAL_INVERTERS:
        raise ValueError(f"unknown margin type for '{asset}': {mtype!r}")
    par = margin.get("par")
    if not isinstance(par, dict):
        raise ValueError(f"margin '{asset}' missing 'par' dict")

    required = _MARGIN_PARAMS[mtype]
    missing = [key for key in required if key not in par]
    if missing:
        raise ValueError(
            f"margin '{asset}' missing required parameter(s): {', '.join(missing)}"
        )

    values = {}
    for key in required:
        raw = par[key]
        if isinstance(raw, bool):
            raise ValueError(f"margin '{asset}' parameter '{key}' must be numeric")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"margin '{asset}' parameter '{key}' must be numeric")
        if not np.isfinite(value):
            raise ValueError(f"margin '{asset}' parameter '{key}' must be finite")
        values[key] = value

    if mtype == "student_t":
        if values["df"] <= 0:
            raise ValueError(f"margin '{asset}' df must be positive")
        if values["scale"] <= 0:
            raise ValueError(f"margin '{asset}' scale must be positive")
    elif mtype == "nig":
        if values["alpha"] <= 0:
            raise ValueError(f"margin '{asset}' alpha must be positive")
        if values["delta"] <= 0:
            raise ValueError(f"margin '{asset}' delta must be positive")
        if abs(values["beta"]) >= values["alpha"]:
            raise ValueError(f"margin '{asset}' abs(beta) must be less than alpha")
    elif mtype == "alpha_stable":
        if not (0 < values["alpha"] <= 2):
            raise ValueError(f"margin '{asset}' alpha must be in (0, 2]")
        if not (-1 <= values["beta"] <= 1):
            raise ValueError(f"margin '{asset}' beta must be in [-1, 1]")
        if values["c"] <= 0:
            raise ValueError(f"margin '{asset}' c must be positive")
    elif mtype == "gpd":
        if values["scale"] <= 0:
            raise ValueError(f"margin '{asset}' scale must be positive")

    return mtype, par


def simulate(
    copula: Literal["gaussian", "t", "vine"],
    margins: Dict[str, Dict],
    n_draws: int = 50000,
    seed: Optional[int] = None,
    vine_dict: Optional[Dict] = None,
    nu: Optional[float] = None,
    corr_matrix: Optional[np.ndarray] = None,
) -> pl.DataFrame:
    """
    Simulate correlated returns using specified copula and margins.
    
    Parameters
    ----------
    copula : str
        Copula type: "gaussian", "t", or "vine"
    margins : dict
        Mapping of asset names to margin specifications
        e.g., {"AAPL": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}}}
    n_draws : int
        Number of simulation draws (paths)
    seed : int, optional
        Random seed for reproducibility
    vine_dict : dict, optional
        Vine configuration for vine copula (output from pyreto.vine.fit())
    nu : float, optional
        Degrees of freedom for t-copula (default: 5.0)
    corr_matrix : np.ndarray, optional
        Correlation matrix for gaussian/t copula (auto-computed as identity if None)
        
    Returns
    -------
    pl.DataFrame
        DataFrame with columns for each asset, shape (n_draws, n_assets)
        
    Raises
    ------
    ValueError
        If copula type unknown, margins invalid, or correlation not positive definite
        
    Examples
    --------
    >>> margins = {
    ...     "SPY": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}},
    ...     "TLT": {"type": "nig", "par": {"alpha": 2.0, "beta": 0.0, "mu": 0.0, "delta": 0.01}}
    ... }
    >>> corr = np.array([[1.0, -0.3], [-0.3, 1.0]])
    >>> sim = pr.mc.simulate("gaussian", margins, n_draws=10000, seed=42, corr_matrix=corr)
    """
    assets = list(margins)
    if not assets:
        raise ValueError("margins dict cannot be empty")
    if n_draws <= 0:
        raise ValueError("n_draws must be positive")

    n_assets = len(assets)
    validated = {asset: _validate_margin(asset, margins[asset]) for asset in assets}

    rng = np.random.default_rng(seed)

    # Validate and setup correlation matrix
    if corr_matrix is None:
        corr_matrix = np.eye(n_assets)
    else:
        corr_matrix = np.asarray(corr_matrix, dtype=float)
        if corr_matrix.shape != (n_assets, n_assets):
            raise ValueError(f"corr_matrix shape {corr_matrix.shape} doesn't match n_assets {n_assets}")
        if not np.isfinite(corr_matrix).all():
            raise ValueError("corr_matrix must be finite")
        if not np.allclose(corr_matrix, corr_matrix.T, atol=1e-8):
            raise ValueError("corr_matrix must be symmetric")
        if not np.allclose(np.diag(corr_matrix), 1.0, atol=1e-8):
            raise ValueError("corr_matrix must have ones on the diagonal")
        # Check if correlation matrix is positive semi-definite
        eigenvalues = np.linalg.eigvalsh(corr_matrix)
        if np.any(eigenvalues < -1e-8):
            raise ValueError("corr_matrix is not positive semi-definite")

    # Generate correlated uniform draws based on copula type
    if copula == "gaussian":
        # Cholesky decomposition for correlated normals
        try:
            L = np.linalg.cholesky(corr_matrix)
        except np.linalg.LinAlgError:
            # Add small jitter for numerical stability
            corr_matrix = corr_matrix + np.eye(n_assets) * 1e-6
            L = np.linalg.cholesky(corr_matrix)
        
        uncorrelated_normals = rng.standard_normal((n_draws, n_assets))
        correlated_normals = uncorrelated_normals @ L.T
        uniforms = stats.norm.cdf(correlated_normals)
        
    elif copula == "t":
        dof = nu if nu is not None else 5.0
        
        # For t-copula, we need multivariate t with correlation structure
        # Method: Y = sqrt(W) * Z where W ~ InvChiSq(dof) and Z ~ N(0, Sigma)
        try:
            L = np.linalg.cholesky(corr_matrix)
        except np.linalg.LinAlgError:
            corr_matrix = corr_matrix + np.eye(n_assets) * 1e-6
            L = np.linalg.cholesky(corr_matrix)
        
        # Generate multivariate normal
        uncorrelated_normals = rng.standard_normal((n_draws, n_assets))
        correlated_normals = uncorrelated_normals @ L.T
        
        # Mix with inverse chi-squared for multivariate t
        W = dof / rng.chisquare(dof, size=n_draws)
        t_draws = correlated_normals * np.sqrt(W[:, np.newaxis])
        
        # Convert to uniforms via t CDF
        uniforms = stats.t.cdf(t_draws, df=dof)
        
    elif copula == "vine":
        if vine_dict is None:
            raise ValueError("vine_dict required for vine copula")
        # Delegate to vine.simulate
        from . import vine as vine_module
        vine_uniforms = vine_module.simulate(vine_dict, n_draws=n_draws, seed=seed)
        uniforms = vine_uniforms.to_numpy()
        
    else:
        raise ValueError("copula must be 'gaussian', 't', or 'vine'")

    # Ensure uniforms is 2D for consistent indexing
    uniforms = np.atleast_2d(uniforms)
    if uniforms.shape != (n_draws, n_assets):
        uniforms = uniforms.reshape(n_draws, n_assets)

    # Apply inverse CDFs.
    out = {}
    for i, asset in enumerate(assets):
        mtype, par = validated[asset]
        out[asset] = _MARGINAL_INVERTERS[mtype](uniforms[:, i], par)

    return pl.DataFrame(out)


def simulate_portfolio(
    weights: np.ndarray,
    mc_returns: pl.DataFrame,
    rebalance_freq: Optional[int] = None,
) -> pl.Series:
    """
    Compute portfolio returns from simulated asset returns.
    
    Parameters
    ----------
    weights : np.ndarray
        Portfolio weights (must sum to 1), shape (n_assets,)
    mc_returns : pl.DataFrame
        Output from simulate(), shape (n_draws, n_assets)
    rebalance_freq : int, optional
        Rebalancing frequency in days (None = buy-and-hold)
        
    Returns
    -------
    pl.Series
        Portfolio returns series, shape (n_draws,)
        
    Raises
    ------
    ValueError
        If weights don't sum to 1.0 or dimensions mismatch
    """
    w = np.asarray(weights, dtype=float)

    if w.ndim != 1:
        raise ValueError("weights must be 1-dimensional")
    if np.any(w < 0):
        raise ValueError("weights must be non-negative")
    if not np.allclose(w.sum(), 1.0):
        raise ValueError("weights must sum to 1")
    if len(w) != len(mc_returns.columns):
        raise ValueError("weights length must match number of assets")

    returns_array = mc_returns.to_numpy()
    
    if rebalance_freq is None:
        # Buy-and-hold: simple weighted sum (assuming log-returns)
        portfolio_returns = returns_array @ w
    else:
        # Discrete rebalancing not supported in basic implementation
        # Fall back to buy-and-hold with warning
        import warnings
        warnings.warn("rebalance_freq not fully implemented, using buy-and-hold")
        portfolio_returns = returns_array @ w

    return pl.Series("portfolio_return", portfolio_returns)


def es_decomp(
    portfolio_returns: np.ndarray,
    asset_returns: np.ndarray,
    alpha: float = 0.01,
    weights: Optional[np.ndarray] = None,
) -> Dict[str, np.ndarray]:
    """
    Expected Shortfall decomposition into component contributions.

    Sign convention: returns are signed profit and loss, so negative values are
    losses. The tail is the set of the worst ``ceil(alpha * n_draws)``
    portfolio returns.

    For a linear portfolio ``P = sum_i w_i * X_i`` the Euler allocation is
    exact at the tail subset level::

        component_contrib_i = w_i * E[X_i | tail]
        ES = sum_i component_contrib_i

    Parameters
    ----------
    portfolio_returns : np.ndarray
        Portfolio returns, shape (n_draws,)
    asset_returns : np.ndarray
        Individual asset returns, shape (n_draws, n_assets)
    alpha : float
        Tail probability (default: 0.01 for 99% ES)
    weights : np.ndarray, optional
        Portfolio weights used for component attribution

    Returns
    -------
    dict
        {
            "es_total": float,               # Portfolio ES (mean of tail returns)
            "marginal_contrib": np.ndarray,  # E[X_i | tail] per asset
            "component_contrib": np.ndarray, # w_i * E[X_i | tail] when weights given,
                                             # otherwise same as marginal_contrib
            "pct_contrib": np.ndarray,       # Share of es_total (sums to 1)
            "tail_assets": np.ndarray        # Boolean mask of tail draws
        }

    Notes
    -----
    ``marginal_contrib`` keeps its earlier meaning, the average asset return in
    the tail. It is not portfolio-weighted; use ``component_contrib`` for the
    Euler contribution. Without ``weights``, ``pct_contrib`` normalises the
    unweighted tail means by their sum.
    """
    portfolio_returns = np.asarray(portfolio_returns, dtype=float)
    asset_returns = np.asarray(asset_returns, dtype=float)

    if not (0 < alpha < 1):
        raise ValueError("Alpha must be between 0 and 1")
    if portfolio_returns.ndim != 1:
        raise ValueError("portfolio_returns must be 1-dimensional")
    if asset_returns.ndim != 2:
        raise ValueError("asset_returns must be 2-dimensional")
    if len(portfolio_returns) != asset_returns.shape[0]:
        raise ValueError("portfolio_returns and asset_returns must have same number of draws")

    n_draws = len(portfolio_returns)
    n_assets = asset_returns.shape[1]

    # Exact tail subset: worst ceil(alpha * n_draws) draws, deterministic on ties.
    k = min(n_draws, max(1, int(np.ceil(alpha * n_draws))))
    tail_mask = np.zeros(n_draws, dtype=bool)
    order = np.argsort(portfolio_returns, kind="mergesort")
    tail_mask[order[:k]] = True

    es_total = float(np.mean(portfolio_returns[tail_mask]))
    marginal_contrib = np.mean(asset_returns[tail_mask], axis=0)

    if weights is not None:
        weights = np.asarray(weights, dtype=float)
        if len(weights) != n_assets:
            raise ValueError("weights length must match number of assets")
        if not np.isfinite(weights).all():
            raise ValueError("weights must be finite")
        component_contrib = weights * marginal_contrib
        if abs(es_total) > 1e-10:
            pct_contrib = component_contrib / es_total
        else:
            pct_contrib = np.ones(n_assets) / n_assets
    else:
        component_contrib = marginal_contrib.copy()
        total_marginal = np.sum(marginal_contrib)
        if abs(total_marginal) > 1e-10:
            pct_contrib = marginal_contrib / total_marginal
        else:
            pct_contrib = np.ones(n_assets) / n_assets

    return {
        "es_total": es_total,
        "marginal_contrib": marginal_contrib,
        "component_contrib": component_contrib,
        "pct_contrib": pct_contrib,
        "tail_assets": tail_mask,
    }
