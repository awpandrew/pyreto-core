"""Normal-Inverse Gaussian distribution functions.

Uses SciPy's ``norminvgauss`` implementation. The pyreto parameters map as
``a = alpha * delta``, ``b = beta * delta``, ``loc = mu`` and ``scale = delta``.
"""

import numpy as np
from scipy.integrate import quad
from scipy.stats import norminvgauss

from .util import validate_alpha, validate_returns


_N_PARAMS = 4  # alpha, beta, delta, mu; gamma is derived


def _params(par):
    alpha = float(par["alpha"])
    beta = float(par["beta"])
    delta = float(par["delta"])
    mu = float(par["mu"])
    if alpha <= 0:
        raise ValueError("alpha must be positive")
    if delta <= 0:
        raise ValueError("delta must be positive")
    if abs(beta) >= alpha:
        raise ValueError("abs(beta) must be less than alpha")
    return alpha, beta, delta, mu


def _scipy_params(par):
    alpha, beta, delta, mu = _params(par)
    return alpha * delta, beta * delta, mu, delta


def fit(returns):
    """Fit a Normal-Inverse Gaussian distribution using maximum likelihood.

    Parameters
    ----------
    returns : array-like
        Array of return observations.

    Returns
    -------
    dict
        Fitted parameters ``{'alpha', 'beta', 'delta', 'mu', 'gamma'}``.
    """
    returns = validate_returns(returns)
    a, b, loc, scale = norminvgauss.fit(returns)
    if not all(np.isfinite([a, b, loc, scale])) or scale <= 0 or abs(b) >= a:
        raise RuntimeError("NIG maximum likelihood fit failed to converge")
    alpha = float(a / scale)
    beta = float(b / scale)
    delta = float(scale)
    mu = float(loc)
    gamma = float(np.sqrt(max(alpha**2 - beta**2, 0.0)))
    return {
        "alpha": alpha,
        "beta": beta,
        "delta": delta,
        "mu": mu,
        "gamma": gamma,
    }


def pdf(x, par):
    """Probability density function."""
    a, b, loc, scale = _scipy_params(par)
    values = norminvgauss.pdf(np.asarray(x, dtype=float), a, b, loc=loc, scale=scale)
    return np.atleast_1d(values)


def cdf(x, par):
    """Cumulative distribution function."""
    a, b, loc, scale = _scipy_params(par)
    values = norminvgauss.cdf(np.asarray(x, dtype=float), a, b, loc=loc, scale=scale)
    return np.atleast_1d(values)


def ppf(q, par):
    """Percent point function (inverse CDF)."""
    a, b, loc, scale = _scipy_params(par)
    values = norminvgauss.ppf(np.atleast_1d(np.asarray(q, dtype=float)), a, b, loc=loc, scale=scale)
    return np.atleast_1d(values)


def var(alpha, par):
    """Value at Risk at significance level ``alpha``."""
    validate_alpha(alpha)
    return float(ppf(alpha, par)[0])


def es(alpha, par):
    """Expected Shortfall at significance level ``alpha``."""
    validate_alpha(alpha)
    a, b, loc, scale = _scipy_params(par)
    var_value = var(alpha, par)

    def integrand(t):
        return t * float(norminvgauss.pdf(t, a, b, loc=loc, scale=scale))

    value, _ = quad(integrand, -np.inf, var_value, limit=100)
    return float(value / alpha)


def loglik(returns, par):
    """Log-likelihood of ``returns`` under the fitted parameters."""
    returns = np.asarray(returns, dtype=float)
    a, b, loc, scale = _scipy_params(par)
    values = norminvgauss.logpdf(returns, a, b, loc=loc, scale=scale)
    return float(np.sum(values))


def aic(returns, par):
    """Akaike Information Criterion (lower is better).

    Counts the four free parameters. ``gamma`` is derived from ``alpha`` and
    ``beta`` and is not counted.
    """
    return float(2 * _N_PARAMS - 2 * loglik(returns, par))


def bic(returns, par):
    """Bayesian Information Criterion (lower is better).

    Counts the four free parameters. ``gamma`` is derived from ``alpha`` and
    ``beta`` and is not counted.
    """
    n = len(np.asarray(returns, dtype=float))
    return float(_N_PARAMS * np.log(n) - 2 * loglik(returns, par))
