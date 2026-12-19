"""Alpha-stable distribution functions.

Uses SciPy's ``levy_stable`` implementation with the S1 parameterisation. The
characteristic function is

    exp(i * mu * t - |c * t|**alpha * (1 - i * beta * sign(t) * tan(pi * alpha / 2)))

for ``alpha != 1``. ``alpha=2`` is the Gaussian case and ``alpha=1`` is the
Cauchy case.
"""

import numpy as np
from scipy.integrate import quad
from scipy.optimize import minimize
from scipy.stats import levy_stable

from .util import validate_alpha, validate_returns


def _params(par):
    alpha = float(par["alpha"])
    beta = float(par["beta"])
    c = float(par["c"])
    mu = float(par["mu"])
    if not (0 < alpha <= 2):
        raise ValueError("alpha must be in (0, 2]")
    if not (-1 <= beta <= 1):
        raise ValueError("beta must be in [-1, 1]")
    if c <= 0:
        raise ValueError("c must be positive")
    return alpha, beta, c, mu


def _quantile_ratios(probs, alpha, beta):
    q = levy_stable.ppf(probs, alpha=alpha, beta=beta)
    spread = q[3] - q[1]
    tail = q[4] - q[0]
    if not np.isfinite(spread) or spread <= 0 or not np.isfinite(tail) or tail <= 0:
        return None
    return tail / spread, (q[4] + q[0] - 2 * q[2]) / tail


def fit(returns):
    """Fit an alpha-stable distribution using a quantile estimator.

    Estimates stability and skewness from the 5th, 25th, 50th, 75th and 95th
    sample quantiles (McCulloch-style), then solves for scale and location by
    least squares on the same quantiles. Fast and stable for tail-risk work.

    Parameters
    ----------
    returns : array-like
        Array of return observations.

    Returns
    -------
    dict
        Fitted parameters ``{'alpha', 'beta', 'c', 'mu'}``.

    Notes
    -----
    This is a fast quantile (McCulloch-style) estimator, not maximum
    likelihood. It can be biased in small samples or with extreme skew, so
    treat the result as a starting point for risk analysis rather than a
    guaranteed MLE fit.
    """
    returns = validate_returns(returns)
    probs = np.array([0.05, 0.25, 0.50, 0.75, 0.95])
    observed = np.quantile(returns, probs)
    tail = observed[4] - observed[0]
    spread = observed[3] - observed[1]
    if not np.isfinite(tail) or tail <= 0 or not np.isfinite(spread) or spread <= 0:
        raise ValueError("returns must have non-zero spread")
    target_tail_ratio = tail / spread
    target_skew_ratio = (observed[4] + observed[0] - 2 * observed[2]) / tail

    def objective(params):
        alpha, beta = float(params[0]), float(params[1])
        if not (0.1 <= alpha <= 2.0) or not (-1.0 <= beta <= 1.0):
            return 1e6
        ratios = _quantile_ratios(probs, alpha, beta)
        if ratios is None:
            return 1e6
        tail_ratio, skew_ratio = ratios
        return float(
            (np.log(target_tail_ratio) - np.log(tail_ratio)) ** 2
            + (target_skew_ratio - skew_ratio) ** 2
        )

    result = minimize(
        objective,
        x0=np.array([1.5, 0.0]),
        method="Nelder-Mead",
        options={"maxiter": 60, "xatol": 1e-3, "fatol": 1e-4},
    )
    alpha, beta = result.x
    alpha = float(np.clip(alpha, 0.1, 2.0))
    beta = float(np.clip(beta, -1.0, 1.0))
    if alpha >= 1.995:
        alpha, beta = 2.0, 0.0

    theoretical = levy_stable.ppf(probs, alpha=alpha, beta=beta)
    if np.all(np.isfinite(theoretical)):
        design = np.column_stack([np.ones_like(theoretical), theoretical])
        loc, scale = np.linalg.lstsq(design, observed, rcond=None)[0]
    else:
        loc, scale = float(observed[2]), float(spread)
    if not np.isfinite(scale) or scale <= 0:
        scale = float(np.std(returns) / np.sqrt(2) or 1e-8)
    if not np.isfinite(loc):
        loc = float(np.mean(returns))
    return {
        "alpha": alpha,
        "beta": beta,
        "c": float(scale),
        "mu": float(loc),
    }


def pdf(x, par):
    """Probability density function."""
    alpha, beta, c, mu = _params(par)
    values = levy_stable.pdf(np.asarray(x, dtype=float), alpha=alpha, beta=beta, loc=mu, scale=c)
    return np.atleast_1d(values)


def cdf(x, par):
    """Cumulative distribution function."""
    alpha, beta, c, mu = _params(par)
    values = levy_stable.cdf(np.asarray(x, dtype=float), alpha=alpha, beta=beta, loc=mu, scale=c)
    return np.atleast_1d(values)


def ppf(q, par):
    """Percent point function (inverse CDF)."""
    alpha, beta, c, mu = _params(par)
    values = levy_stable.ppf(np.atleast_1d(np.asarray(q, dtype=float)), alpha=alpha, beta=beta, loc=mu, scale=c)
    return np.atleast_1d(values)


def var(alpha, par):
    """Value at Risk at significance level ``alpha``."""
    validate_alpha(alpha)
    return float(ppf(alpha, par)[0])


def es(alpha, par):
    """Expected Shortfall at significance level ``alpha``.

    Requires stability index ``alpha > 1`` so that the mean is finite.
    """
    validate_alpha(alpha)
    stability, beta, c, mu = _params(par)
    if stability <= 1:
        raise ValueError("Expected Shortfall requires stability alpha > 1")
    var_value = var(alpha, par)

    def integrand(t):
        return t * float(levy_stable.pdf(t, alpha=stability, beta=beta, loc=mu, scale=c))

    value, _ = quad(integrand, -np.inf, var_value, limit=100)
    return float(value / alpha)


def loglik(returns, par):
    """Log-likelihood of ``returns`` under the fitted parameters."""
    returns = np.asarray(returns, dtype=float)
    alpha, beta, c, mu = _params(par)
    values = levy_stable.logpdf(returns, alpha=alpha, beta=beta, loc=mu, scale=c)
    return float(np.sum(values))


def aic(returns, par):
    """Akaike Information Criterion (lower is better)."""
    return float(2 * len(par) - 2 * loglik(returns, par))


def bic(returns, par):
    """Bayesian Information Criterion (lower is better)."""
    n = len(np.asarray(returns, dtype=float))
    return float(len(par) * np.log(n) - 2 * loglik(returns, par))
