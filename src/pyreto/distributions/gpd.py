"""Generalised Pareto Distribution - pure functions for Peaks Over Threshold."""

import numpy as np
from scipy.stats import genpareto
from scipy.integrate import quad

from .util import validate_returns, validate_alpha


def fit(returns, threshold=None):
    """Fit Generalised Pareto Distribution using MLE.

    Parameters
    ----------
    returns : array-like
        Array of returns. If ``threshold`` is given, these are raw returns and
        exceedances above it are fitted (see :func:`fit_excesses`). Otherwise
        all values are treated as the GPD sample and ``loc`` is estimated.
    threshold : float, optional
        Peaks-over-threshold cut-off. When provided, ``loc`` is fixed at 0 on
        the excess scale and the fitted model is the distribution of
        ``returns - threshold`` for returns above the threshold.

    Returns
    -------
    dict
        Fitted parameters: {'c': float, 'loc': float, 'scale': float}
        c: shape parameter
        loc: location parameter (0.0 for excess fits, estimated otherwise)
        scale: scale parameter
    """
    returns = validate_returns(returns)
    if threshold is not None:
        return fit_excesses(returns, threshold)
    c, loc, scale = genpareto.fit(returns)
    return {'c': float(c), 'loc': float(loc), 'scale': float(scale)}


def fit_excesses(returns, threshold):
    """Fit a peaks-over-threshold GPD to excesses above ``threshold``.

    Extracts ``y = returns[returns > threshold] - threshold`` and fits a GPD
    with location fixed at zero. ``loglik``, ``aic`` and ``bic`` accept the
    same ``threshold`` argument and operate on the same exceedance set.
    ``pdf``, ``cdf``, ``ppf``, ``var`` and ``es`` use the returned ``par`` on
    the excess scale. For original-scale risk add ``threshold`` to the result.

    Parameters
    ----------
    returns : array-like
        Raw return observations.
    threshold : float
        Peaks-over-threshold cut-off.

    Returns
    -------
    dict
        Fitted parameters ``{'c', 'loc', 'scale'}`` with ``loc == 0.0``.
    """
    returns = validate_returns(returns)
    threshold = float(threshold)
    if not np.isfinite(threshold):
        raise ValueError("threshold must be finite")
    excesses = returns[returns > threshold] - threshold
    if excesses.size == 0:
        raise ValueError("No returns exceed threshold")
    excesses = validate_returns(excesses)
    c, loc, scale = genpareto.fit(excesses, floc=0)
    if not np.isfinite(scale) or scale <= 0:
        raise RuntimeError("GPD excess fit failed to converge")
    return {'c': float(c), 'loc': float(loc), 'scale': float(scale)}


def pdf(x, par):
    """Probability density function.

    Parameters
    ----------
    x : array-like
        Points at which to evaluate PDF
    par : dict
        Parameters from fit()

    Returns
    -------
    ndarray
        PDF values
    """
    result = genpareto.pdf(x, **par)
    if np.ndim(result) == 0:
        return np.array([result])
    return result


def cdf(x, par):
    """Cumulative distribution function.

    Parameters
    ----------
    ----------
    x : array-like
        Points at which to evaluate CDF
    par : dict
        Parameters from fit()

    Returns
    -------
    ndarray
        CDF values
    """
    result = genpareto.cdf(x, **par)
    if np.ndim(result) == 0:
        return np.array([result])
    return result


def ppf(q, par):
    """Percent point function (inverse CDF).

    Parameters
    ----------
    q : array-like
        Quantiles to evaluate
    par : dict
        Parameters from fit()

    Returns
    -------
    ndarray
        PPF values
    """
    result = genpareto.ppf(q, **par)
    if np.ndim(result) == 0:
        return np.array([result])
    return result


def var(alpha, par):
    """Value at Risk at significance level alpha.

    Parameters
    ----------
    alpha : float
        Significance level (0 < alpha < 1)
    par : dict
        Parameters from fit()

    Returns
    -------
    float
        VaR value
    """
    validate_alpha(alpha)
    result = ppf(alpha, par)
    if np.ndim(result) == 0:
        return float(result)
    else:
        return float(result[0])


def es(alpha, par):
    """Expected Shortfall at significance level alpha.

    Parameters
    ----------
    alpha : float
        Significance level (0 < alpha < 1)
    par : dict
        Parameters from fit()

    Returns
    -------
    float
        ES value
    """
    validate_alpha(alpha)
    var_val = var(alpha, par)

    def integrand(x):
        return x * float(genpareto.pdf(x, **par))

    # GPD support is [loc, inf) for c >= 0 and [loc, loc - scale/c] for c < 0.
    lower = float(par['loc'])
    upper = float(var_val)
    if par['c'] < 0:
        upper = min(upper, lower - float(par['scale']) / float(par['c']))
    if upper <= lower:
        return float(var_val)
    es_val, _ = quad(integrand, lower, upper, limit=100)
    return float(es_val / alpha)


def loglik(returns, par, threshold=None):
    """Calculate log-likelihood for Generalized Pareto Distribution.
    
    For peaks-over-threshold, only exceedances are used.
    
    Parameters
    ----------
    returns : np.ndarray
        Return observations (or exceedances if threshold provided)
    par : dict
        {"c": float (shape), "loc": float (location), "scale": float (scale)}
    threshold : float, optional
        If provided, returns are filtered to y = returns - threshold > 0
        
    Returns
    -------
    float
        Log-likelihood value (higher is better)
    """
    returns = np.asarray(returns, dtype=float)
    
    # Filter exceedances if threshold provided
    if threshold is not None:
        y = returns[returns > threshold] - threshold
    else:
        y = returns - par['loc']  # Standardize to location = 0
    
    n = len(y)
    if n == 0:
        return -np.inf
    
    xi = par['c']  # shape parameter
    sigma = par['scale']
    
    # GPD log-likelihood
    # For xi != 0: LL = -n*log(sigma) - (1 + 1/xi) * sum(log(1 + xi*y/sigma))
    # For xi == 0 (exponential): LL = -n*log(sigma) - sum(y/sigma)
    
    if abs(xi) < 1e-10:
        # Exponential case (xi -> 0)
        ll = -n * np.log(sigma) - np.sum(y) / sigma
    else:
        # General case
        # Check support: 1 + xi*y/sigma > 0
        z = 1 + xi * y / sigma
        if np.any(z <= 0):
            return -np.inf
        ll = -n * np.log(sigma) - (1 + 1/xi) * np.sum(np.log(z))
    
    return float(ll)


def aic(returns, par, threshold=None, n_params=None):
    """Calculate Akaike Information Criterion.

    Parameters
    ----------
    returns : np.ndarray
        Return observations
    par : dict
        Fitted parameters
    threshold : float, optional
        Threshold for peaks-over-threshold. When set, the location is fixed
        and only ``c`` and ``scale`` count as free parameters.
    n_params : int, optional
        Explicit free-parameter count, overriding the default.

    Returns
    -------
    float
        AIC = 2k - 2*loglik (lower is better)
    """
    if n_params is not None:
        k = int(n_params)
    elif threshold is not None:
        k = 2
    else:
        k = len(par)
    ll = loglik(returns, par, threshold)
    return float(2 * k - 2 * ll)


def bic(returns, par, threshold=None, n_params=None):
    """Calculate Bayesian Information Criterion.

    Parameters
    ----------
    returns : np.ndarray
        Return observations
    par : dict
        Fitted parameters
    threshold : float, optional
        Threshold for peaks-over-threshold. When set, only exceedances count
        toward the sample size and only ``c`` and ``scale`` are free.
    n_params : int, optional
        Explicit free-parameter count, overriding the default.

    Returns
    -------
    float
        BIC = k*log(n) - 2*loglik (lower is better)
    """
    returns_arr = np.asarray(returns, dtype=float)
    if threshold is not None:
        n = int(np.sum(returns_arr > threshold))
    else:
        n = len(returns_arr)

    if n_params is not None:
        k = int(n_params)
    elif threshold is not None:
        k = 2
    else:
        k = len(par)
    ll = loglik(returns, par, threshold)
    return float(k * np.log(n) - 2 * ll)
