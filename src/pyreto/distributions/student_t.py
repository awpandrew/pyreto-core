"""Student's T distribution - pure functions."""

import numpy as np
from scipy.stats import t as student_t
from scipy.special import gammaln
from .util import validate_returns, validate_alpha


def fit(returns):
    """Fit Student's T distribution using MLE.

    Parameters
    ----------
    returns : array-like
        Array of returns

    Returns
    -------
    dict
        Fitted parameters: {'df': float, 'loc': float, 'scale': float}
    """
    returns = validate_returns(returns)
    df, loc, scale = student_t.fit(returns)
    return {'df': df, 'loc': loc, 'scale': scale}


def loglik(returns, par):
    """Calculate log-likelihood of returns given Student-t parameters.
    
    Parameters
    ----------
    returns : np.ndarray
        Return observations
    par : dict
        Parameters from fit(): {"df": float, "loc": float, "scale": float}
        
    Returns
    -------
    float
        Log-likelihood value (higher is better)
        
    Notes
    -----
    Uses the analytical formula for numerical stability:
    
    LL = n*log(Γ((ν+1)/2) / (Γ(ν/2)*√(νπ)*σ)) - ((ν+1)/2)*Σlog(1 + ((x-μ)/σ)²/ν)
    """
    returns = np.asarray(returns, dtype=float)
    df = par['df']
    loc = par['loc']
    scale = par['scale']
    
    n = len(returns)
    z = (returns - loc) / scale
    
    # Log-likelihood using gammaln for stability
    log_gamma_ratio = gammaln((df + 1) / 2) - gammaln(df / 2)
    log_const = log_gamma_ratio - 0.5 * np.log(df * np.pi) - np.log(scale)
    
    # Sum of log(1 + z²/ν)
    log_sum = np.sum(np.log1p(z**2 / df))
    
    ll = n * log_const - ((df + 1) / 2) * log_sum
    return float(ll)


def aic(returns, par):
    """Calculate Akaike Information Criterion.
    
    Parameters
    ----------
    returns : np.ndarray
        Return observations
    par : dict
        Fitted parameters
        
    Returns
    -------
    float
        AIC = 2k - 2*loglik (lower is better)
    """
    k = len(par)  # Number of parameters
    ll = loglik(returns, par)
    return float(2 * k - 2 * ll)


def bic(returns, par):
    """Calculate Bayesian Information Criterion.
    
    Parameters
    ----------
    returns : np.ndarray
        Return observations
    par : dict
        Fitted parameters
        
    Returns
    -------
    float
        BIC = k*log(n) - 2*loglik (lower is better)
    """
    n = len(returns)
    k = len(par)
    ll = loglik(returns, par)
    return float(k * np.log(n) - 2 * ll)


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
    return student_t.pdf(x, **par)


def cdf(x, par):
    """Cumulative distribution function.

    Parameters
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
    return student_t.cdf(x, **par)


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
    return student_t.ppf(q, **par)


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
    return float(result) if np.isscalar(result) else float(result[0])


def es(alpha, par):
    """Expected Shortfall at significance level alpha.

    Uses the closed-form lower-tail expectation for the Student-t distribution:

        ES = loc - scale * f_t(q) * (df + q**2) / ((df - 1) * alpha)

    where ``q`` is the standardised alpha quantile and ``f_t`` is the
    standardised Student-t density. Requires ``df > 1`` so the mean exists.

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
    df = float(par['df'])
    loc = float(par['loc'])
    scale = float(par['scale'])
    if df <= 1:
        raise ValueError("Expected Shortfall requires df > 1")

    q = float(student_t.ppf(alpha, df))
    density = float(student_t.pdf(q, df))
    return float(loc - scale * density * (df + q * q) / ((df - 1) * alpha))
