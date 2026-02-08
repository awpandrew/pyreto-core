"""Normal-Inverse Gaussian distribution - pure functions."""

import numpy as np
from scipy.optimize import minimize
from scipy.special import kv as bessel_k, k1e
from scipy.integrate import quad
from scipy.optimize import brentq
from .util import validate_returns, validate_alpha


def _pdf_single(x, alpha, beta, delta, mu):
    """PDF for single point with log-space calculations for numerical stability."""
    gamma = np.sqrt(alpha**2 - beta**2)
    z = (x - mu) / delta
    q = delta * np.sqrt(1 + z**2)
    
    # Use log-space calculations to avoid overflow
    # NIG PDF: f(x) = (α*δ*K₁(α*q) / (π*q)) * exp(δ*γ + β*(x-μ))
    # where q = sqrt(δ² + (x-μ)²)
    
    # log numerator: log(α*δ) + log(K₁(α*q))
    # Use exponentially scaled Bessel function k1e to avoid overflow
    alpha_q = alpha * q
    log_num = np.log(alpha * delta) + np.log(k1e(alpha_q)) - alpha_q
    log_den = np.log(np.pi) + np.log(q)
    
    # Exponent part in log space: δ*γ + β*(x-μ)
    log_exp_term = delta * gamma + beta * (x - mu)
    
    # Total log PDF
    log_pdf = log_num - log_den + log_exp_term
    
    # Handle overflow/underflow by clipping
    log_pdf = np.clip(log_pdf, -700, 700)  # exp(700) ~ 1e304, exp(-700) ~ 1e-304
    
    return np.exp(log_pdf)


def fit(returns):
    """Fit Normal-Inverse Gaussian distribution using MLE.

    Parameters
    ----------
    returns : array-like
        Array of returns

    Returns
    -------
    dict
        Fitted parameters: {'alpha': float, 'beta': float, 
                           'delta': float, 'mu': float, 'gamma': float}
    """
    returns = validate_returns(returns)

    def neg_loglik(params):
        alpha, beta, delta, mu = params
        if alpha <= 0 or delta <= 0 or abs(beta) >= alpha:
            return 1e10
        try:
            pdf_vals = [_pdf_single(x, alpha, beta, delta, mu)
                        for x in returns]
            return -np.sum(np.log(pdf_vals))
        except:
            return 1e10

    mu0 = np.mean(returns)
    delta0 = np.std(returns) * 0.8
    alpha0 = 2.0
    beta0 = 0.0
    x0 = np.array([alpha0, beta0, delta0, mu0])
    bounds = [(1e-4, 50), (-49, 49), (1e-4, 50), (None, None)]

    res = minimize(neg_loglik, x0, method='SLSQP', bounds=bounds,
                   options={'ftol': 1e-8, 'maxiter': 1000})

    alpha, beta, delta, mu = res.x
    return {'alpha': alpha, 'beta': beta, 'delta': delta, 'mu': mu,
            'gamma': np.sqrt(alpha**2 - beta**2)}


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
    x = np.atleast_1d(x)
    results = np.zeros_like(x)
    for i, xi in enumerate(x):
        results[i] = _pdf_single(
            xi, par['alpha'], par['beta'], par['delta'], par['mu'])
    return results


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
    x = np.atleast_1d(x)
    results = np.zeros_like(x, dtype=float)
    for i, xi in enumerate(x):
        # Ensure xi is a scalar Python float for quad compatibility
        xi_float = float(xi.item() if hasattr(xi, 'item') else xi)
        results[i], _ = quad(lambda xx: pdf(xx, par)[0], -np.inf, xi_float)
    return results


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
    q = np.atleast_1d(q)
    results = np.zeros_like(q)

    for i, qi in enumerate(q):
        def f(x):
            return cdf(np.array([x]), par)[0] - qi
        results[i] = brentq(f, -10, 10)

    return results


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
    return ppf(alpha, par)[0]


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
        return x * pdf(x, par)[0]

    es_val, _ = quad(integrand, -np.inf, var_val)
    return es_val / alpha


def loglik(returns, par):
    """Calculate log-likelihood for Normal Inverse Gaussian.
    
    NIG density: f(x; α,β,μ,δ) = (α*δ*K₁(α*√(δ²+(x-μ)²)) / (π*√(δ²+(x-μ)²))) * exp(δ*γ + β*(x-μ))
    where γ = √(α² - β²) and K₁ is modified Bessel function of 2nd kind.
    
    Uses log-space calculations to avoid overflow.
    
    Parameters
    ----------
    returns : np.ndarray
        Return observations
    par : dict
        Parameters from fit(): {"alpha": float, "beta": float, "mu": float, "delta": float}
        
    Returns
    -------
    float
        Log-likelihood value (higher is better)
    """
    returns = np.asarray(returns, dtype=float)
    alpha = par['alpha']
    beta = par['beta']
    mu = par['mu']
    delta = par['delta']
    gamma = np.sqrt(alpha**2 - beta**2)
    
    n = len(returns)
    
    # Compute log-likelihood sum
    log_pdf_sum = 0.0
    for x in returns:
        z = (x - mu) / delta
        q = delta * np.sqrt(1 + z**2)
        alpha_q = alpha * q
        
        # Log PDF components
        log_num = np.log(alpha * delta) + np.log(k1e(alpha_q)) - alpha_q
        log_den = np.log(np.pi) + np.log(q)
        log_exp_term = delta * gamma + beta * (x - mu)
        
        log_pdf = log_num - log_den + log_exp_term
        log_pdf_sum += np.clip(log_pdf, -700, 700)
    
    return float(log_pdf_sum)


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
    k = len(par)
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
