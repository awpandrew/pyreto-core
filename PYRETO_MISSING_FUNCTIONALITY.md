# Pyreto Library - Missing Functionality Specification

**Version:** pyreto 1.1.1 (current) → Target 1.2.0  
**Project:** Wuji Risk Analysis Platform  
**Date:** 2026-02-08

This document specifies all missing functionality in pyreto that is required for the Wuji project. Another kimi instance should implement these features following the "classless, pure functions" philosophy.

---

## Executive Summary

Pyreto 1.1.1 has **stub implementations** for several critical modules. The following need to be fully implemented:

| Priority | Module | Status | Impact |
|----------|--------|--------|--------|
| 🔴 High | `pyreto.mc` | Stub only | Monte Carlo simulation - core to Wuji |
| 🔴 High | `pyreto.bootstrap` | Stub only | ES confidence intervals - required for Pro tier |
| 🔴 High | `loglik()` functions | Missing | AIC/BIC calculation - model selection |
| 🟡 Medium | `pyreto.vine` | Partial | Needs `pyvinecop` integration for full functionality |
| 🟡 Medium | NIG numerical stability | Broken | Overflow in exp calculations |
| 🟢 Low | `alpha_stable` | Incomplete | FFT-based PDF not implemented |

---

## 1. Monte Carlo Simulation Module (`pyreto.mc`)

### Current State
Module exists but all functions raise `NotImplementedError` or return placeholder values.

### Required API

```python
# pyreto/mc.py

import numpy as np
import polars as pl
from typing import Dict, Literal, Optional

def simulate(
    copula: Literal["gaussian", "t", "vine"],
    margins: Dict[str, Dict],  # {"AAPL": {"type": "student_t", "par": {...}}}
    n_draws: int = 50000,
    seed: Optional[int] = None,
    vine_dict: Optional[Dict] = None,
    nu: Optional[float] = None,  # For t-copula degrees of freedom
    corr_matrix: Optional[np.ndarray] = None,  # For gaussian/t copula
) -> pl.DataFrame:
    """
    Simulate correlated returns using specified copula and margins.
    
    Parameters
    ----------
    copula : str
        Copula type: "gaussian", "t", or "vine"
    margins : dict
        Mapping of asset names to margin specifications
    n_draws : int
        Number of simulation draws (paths)
    seed : int, optional
        Random seed for reproducibility
    vine_dict : dict, optional
        Vine configuration for vine copula (output from pyreto.vine.fit())
    nu : float, optional
        Degrees of freedom for t-copula (default: 5.0)
    corr_matrix : np.ndarray, optional
        Correlation matrix for gaussian/t copula (auto-computed if None)
        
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
    pass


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
    pass


def es_decomp(
    portfolio_returns: np.ndarray,
    asset_returns: np.ndarray,
    alpha: float = 0.01,
    weights: Optional[np.ndarray] = None,
) -> Dict[str, np.ndarray]:
    """
    Expected Shortfall decomposition into component contributions.
    
    Parameters
    ----------
    portfolio_returns : np.ndarray
        Portfolio returns, shape (n_draws,)
    asset_returns : np.ndarray
        Individual asset returns, shape (n_draws, n_assets)
    alpha : float
        Tail probability (default: 0.01 for 99% ES)
    weights : np.ndarray, optional
        Portfolio weights for attribution calculation
        
    Returns
    -------
    dict
        {
            "es_total": float,           # Portfolio ES
            "marginal_contrib": np.ndarray,  # Per-asset marginal contribution
            "pct_contrib": np.ndarray,   # Percentage contribution (sums to 100%)
            "tail_assets": np.ndarray    # Boolean mask of assets in tail
        }
        
    Notes
    -----
    Uses the Euler allocation principle: ES = sum(w_i * dES/dw_i)
    """
    pass
```

### Implementation Notes

1. **Gaussian Copula:** Use Cholesky decomposition of correlation matrix
2. **t-Copula:** Multivariate t distribution with correlation structure
3. **Vine Copula:** Delegate to pyvinecoplib if available, fallback to Gaussian
4. **Marginal Transforms:** Use PPF (inverse CDF) of fitted margins on uniform samples
5. **Performance:** Target <2s for 50k draws × 10 assets on CPU

---

## 2. Bootstrap Confidence Module (`pyreto.bootstrap`)

### Current State
Module exists but functions return placeholder values.

### Required API

```python
# pyreto/bootstrap.py

import numpy as np
from typing import Literal, Dict, Optional, Callable

def blocks(
    returns: np.ndarray,
    block_len: int,
    n_draws: int = 1000,
    seed: Optional[int] = None,
) -> np.ndarray:
    """
    Generate circular block bootstrap samples.
    
    Parameters
    ----------
    returns : np.ndarray
        Return series, shape (n_obs,)
    block_len : int
        Block length for resampling
    n_draws : int
        Number of bootstrap samples to generate
    seed : int, optional
        Random seed for reproducibility
        
    Returns
    -------
    np.ndarray
        Bootstrap samples, shape (n_draws, n_obs)
        
    Notes
    -----
    Uses circular block bootstrap to preserve time-series dependence.
    Block length should be ~O(n^(1/3)) for stationary bootstrap.
    """
    pass


def es_conf(
    returns: np.ndarray,
    alpha: float = 0.01,
    method: Literal["circular", "stationary"] = "circular",
    n_draws: int = 1000,
    block_len: Optional[int] = None,
    seed: Optional[int] = None,
    margin_model: Literal["empirical", "student_t", "nig"] = "empirical",
) -> Dict[str, float]:
    """
    Bootstrap confidence intervals for Expected Shortfall.
    
    Parameters
    ----------
    returns : np.ndarray
        Return series
    alpha : float
        Tail probability for ES calculation
    method : str
        Bootstrap method: "circular" or "stationary"
    n_draws : int
        Number of bootstrap replications
    block_len : int, optional
        Block length (auto-computed as int(3.15 * n_obs**(1/3)) if None)
    seed : int, optional
        Random seed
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
        
    Raises
    ------
    ValueError
        If returns has insufficient observations (< 252)
        
    Examples
    --------
    >>> returns = np.random.standard_t(5, 1000) * 0.01
    >>> conf = pr.bootstrap.es_conf(returns, alpha=0.01, method="circular")
    >>> print(f"ES 99%: {conf['es_mean']:.4f} [{conf['es_low']:.4f}, {conf['es_high']:.4f}]")
    """
    pass


def optimal_block_length(
    returns: np.ndarray,
    max_block: Optional[int] = None,
) -> int:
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
    pass
```

### Implementation Notes

1. **Circular Bootstrap:** Wrap data around (circular) when drawing blocks
2. **Stationary Bootstrap:** Random block lengths with geometric distribution
3. **Block Length:** Default to 3.15 * n^(1/3) per Politis & White
4. **Confidence Level:** Return 90% CI (5th-95th percentile) as default

---

## 3. Log-Likelihood Functions (All Distributions)

### Current State
No `loglik()` function exists. AIC calculation uses manual PDF→log→sum.

### Required API

Add to each distribution module: `student_t.py`, `nig.py`, `gpd.py`, `alpha_stable.py`

```python
# pyreto/distributions/student_t.py (add this function)

def loglik(returns: np.ndarray, par: Dict[str, float]) -> float:
    """
    Calculate log-likelihood of returns given Student-t parameters.
    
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
    Uses the analytical formula, NOT sum(log(pdf())).
    More numerically stable than the PDF approach.
    
    LL = n*log(Γ((ν+1)/2) / (Γ(ν/2)*√(νπ)*σ)) - ((ν+1)/2)*Σlog(1 + ((x-μ)/σ)²/ν)
    """
    pass


def aic(returns: np.ndarray, par: Dict[str, float]) -> float:
    """
    Calculate Akaike Information Criterion.
    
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
    return 2 * k - 2 * ll


def bic(returns: np.ndarray, par: Dict[str, float]) -> float:
    """
    Calculate Bayesian Information Criterion.
    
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
    return k * np.log(n) - 2 * ll
```

### Same API for NIG

```python
# pyreto/distributions/nig.py

def loglik(returns: np.ndarray, par: Dict[str, float]) -> float:
    """
    Calculate log-likelihood for Normal Inverse Gaussian.
    
    NIG density: f(x; α,β,μ,δ) = (α*δ*K₁(α*√(δ²+(x-μ)²)) / (π*√(δ²+(x-μ)²))) * exp(δ*γ + β*(x-μ))
    where γ = √(α² - β²) and K₁ is modified Bessel function of 2nd kind.
    
    Must use log-space calculations to avoid overflow.
    """
    pass
```

### Same API for GPD

```python
# pyreto/distributions/gpd.py

def loglik(returns: np.ndarray, par: Dict[str, float], threshold: Optional[float] = None) -> float:
    """
    Calculate log-likelihood for Generalized Pareto Distribution.
    
    For peaks-over-threshold, only exceedances are used.
    
    Parameters
    ----------
    returns : np.ndarray
        Return observations (or exceedances if threshold provided)
    par : dict
        {"xi": float (shape), "sigma": float (scale)}
    threshold : float, optional
        If provided, returns are filtered to y = returns - threshold > 0
    """
    pass
```

---

## 4. Vine Copula Module Fixes (`pyreto.vine`)

### Current Issues

1. **API Inconsistency:** `vine.fit()` expects Polars DataFrame, but other pyreto functions accept numpy
2. **Missing `pyvinecop`:** Falls back to stub implementation

### Required API

```python
# pyreto/vine.py

def fit(
    data: np.ndarray | pl.DataFrame,
    family_set: Optional[List[str]] = None,
    method: Literal["mle", "itau"] = "mle",
    selcrit: Literal["aic", "bic", "loglik"] = "aic",
    threshold: float = 0.0,
) -> Dict[str, Any]:
    """
    Fit R-vine copula to multivariate data.
    
    Parameters
    ----------
    data : np.ndarray or pl.DataFrame
        Input data, shape (n_obs, n_assets). Can be:
        - Raw returns (will be converted to pseudo-observations)
        - Uniform marginals [0,1] already
    family_set : list of str, optional
        Copula families to consider: ["gumbel", "clayton", "t", "gaussian", "frank", "joe"]
        Default: all available families
    method : str
        Fitting method: "mle" (maximum likelihood) or "itau" (inversion of Kendall's tau)
    selcrit : str
        Family selection criterion: "aic", "bic", or "loglik"
    threshold : float
        Threshold for independence test (0 = test all pairs)
        
    Returns
    -------
    dict (VineDict)
        {
            "type": "vine",
            "vine_type": "R-vine",  # or "C-vine", "D-vine"
            "n_assets": int,
            "n_trees": int,
            "trees": List[TreeDict],
            "families": Dict[str, str],  # edge_id -> family_name
            "params": Dict[str, np.ndarray],  # edge_id -> parameter vector
            "loglik": float,
            "aic": float,
            "bic": float,
            "pseudo_obs": np.ndarray,  # Uniform marginals used for fitting
        }
        
    TreeDict = {
        "tree_id": int,
        "edges": List[EdgeDict]
    }
    
    EdgeDict = {
        "edge_id": str,  # "i_j" format
        "i": int,  # conditioned variable
        "j": int,  # conditioning variable  
        "family": str,  # "gumbel", "t", etc.
        "theta": List[float],  # copula parameters
        "tau": float,  # Kendall's tau
        "loglik": float,
        "aic": float
    }
    """
    pass


def simulate(
    vine_dict: Dict[str, Any],
    n_draws: int = 50000,
    seed: Optional[int] = None,
) -> np.ndarray:
    """
    Simulate from fitted vine copula.
    
    Parameters
    ----------
    vine_dict : dict
        Output from vine.fit()
    n_draws : int
        Number of samples
    seed : int, optional
        Random seed
        
    Returns
    -------
    np.ndarray
        Uniform samples, shape (n_draws, n_assets)
        
    Notes
    -----
    Uses the sequential simulation algorithm for vines.
    """
    pass


def upper_tail_dependence(vine_dict: Dict[str, Any]) -> np.ndarray:
    """
    Calculate upper tail dependence coefficients from vine.
    
    Parameters
    ----------
    vine_dict : dict
        Fitted vine structure
        
    Returns
    -------
    np.ndarray
        Matrix of upper tail dependence coefficients, shape (n_assets, n_assets)
        
    Notes
    -----
    Tail dependence λ_U = lim_{q→1} P(U₂ > q | U₁ > q)
    For Archimedean copulas, can be computed analytically from parameters.
    """
    pass
```

### Implementation Strategy

```python
# Internal implementation pattern

try:
    import pyvinecopulib as pv
    HAS_PYVINECOP = True
except ImportError:
    HAS_PYVINECOP = False

def fit(data, ...):
    # Normalize input
    if isinstance(data, pl.DataFrame):
        data = data.to_numpy()
    
    if HAS_PYVINECOP:
        # Use pyvinecopulib for full functionality
        return _fit_with_pyvinecop(data, ...)
    else:
        # Fallback: Gaussian copula with warning
        import warnings
        warnings.warn("pyvinecopulib not installed, falling back to Gaussian copula")
        return _fit_gaussian_fallback(data, ...)
```

---

## 5. NIG Distribution Numerical Stability

### Current Issues

```
RuntimeWarning: divide by zero encountered in log
RuntimeWarning: overflow encountered in exp
RuntimeWarning: invalid value encountered in scalar multiply
```

### Root Cause

In `nig.pdf()`:
```python
return (numerator / denominator) * np.exp(delta * gamma + beta * (x - mu))
#                                          ^^^^^^^^^^^^^^^ overflows!
```

### Required Fix

```python
# pyreto/distributions/nig.py

def pdf(x: np.ndarray, par: Dict[str, float]) -> np.ndarray:
    """
    NIG PDF with log-space calculations for numerical stability.
    
    Parameters
    ----------
    x : np.ndarray
        Points at which to evaluate PDF
    par : dict
        {"alpha": float, "beta": float, "mu": float, "delta": float}
    """
    alpha = par["alpha"]
    beta = par["beta"] 
    mu = par["mu"]
    delta = par["delta"]
    
    gamma = np.sqrt(alpha**2 - beta**2)
    
    # Compute in log space
    q = np.sqrt(delta**2 + (x - mu)**2)
    
    # log numerator: log(alpha*delta) + log(K1(alpha*q))
    # Use scipy.special.k1e for exponentially scaled Bessel function
    from scipy.special import k1e, log_k1  # if available
    
    log_num = np.log(alpha * delta) + np.log(k1e(alpha * q)) - alpha * q
    log_den = np.log(np.pi) + np.log(q)
    
    # Exponent part in log space: delta*gamma + beta*(x-mu)
    log_exp_term = delta * gamma + beta * (x - mu)
    
    # Total log PDF
    log_pdf = log_num - log_den + log_exp_term
    
    # Handle overflow/underflow
    log_pdf = np.clip(log_pdf, -700, 700)  # exp(700) ~ 1e304, exp(-700) ~ 1e-304
    
    return np.exp(log_pdf)


def fit(returns: np.ndarray, **kwargs) -> Dict[str, float]:
    """
    Fit NIG with improved starting values and bounds.
    
    Add validation:
    - Check for NaN/Inf in returns
    - Use method of moments for starting values
    - Set reasonable bounds for parameters
    - Add fallback to Student-t if fit fails
    """
    pass
```

---

## 6. Alpha-Stable Distribution Completion

### Current State
Module exists but FFT-based PDF is not implemented.

### Required API

```python
# pyreto/distributions/alpha_stable.py

import numpy as np
from scipy.fft import fft, ifft
from typing import Dict

def pdf(x: np.ndarray, par: Dict[str, float], method: str = "fft") -> np.ndarray:
    """
    Alpha-stable PDF via FFT or direct integration.
    
    Parameters
    ----------
    x : np.ndarray
        Points at which to evaluate PDF
    par : dict
        {"alpha": float, "beta": float, "sigma": float, "mu": float}
        - alpha: stability index (0 < alpha ≤ 2)
        - beta: skewness (-1 ≤ beta ≤ 1)
        - sigma: scale (sigma > 0)
        - mu: location
    method : str
        "fft" (fast) or "integration" (accurate)
        
    Returns
    -------
    np.ndarray
        PDF values
        
    Notes
    -----
    For alpha < 0.5, FFT may have numerical issues; fallback to integration.
    """
    pass


def fit(returns: np.ndarray, method: str = "mle") -> Dict[str, float]:
    """
    Fit alpha-stable distribution.
    
    Uses quantile-based method of McCulloch as default (fast),
    with optional MLE refinement (slow but accurate).
    
    Parameters
    ----------
    returns : np.ndarray
        Return observations
    method : str
        "mcculloch" (fast), "mle" (accurate), or "both"
    """
    pass
```

---

## 7. Consistent API Standards

### Required Conventions

All distribution modules must follow:

```python
# 1. Function signatures
fit(returns: np.ndarray, **kwargs) -> Dict[str, float]
pdf(x: np.ndarray, par: Dict[str, float]) -> np.ndarray
cdf(x: np.ndarray, par: Dict[str, float]) -> np.ndarray
ppf(q: np.ndarray, par: Dict[str, float]) -> np.ndarray  # inverse CDF
var(alpha: float, par: Dict[str, float]) -> float  # 0.01 = 1% VaR
es(alpha: float, par: Dict[str, float]) -> float   # Expected Shortfall
loglik(returns: np.ndarray, par: Dict[str, float]) -> float
aic(returns: np.ndarray, par: Dict[str, float]) -> float
bic(returns: np.ndarray, par: Dict[str, float]) -> float

# 2. Return dictionary format
{
    "param_name": float,  # Native Python float, not numpy
    "aic": float,         # Include AIC from fit
    "converged": bool,    # Optimization success flag
    "n_iter": int         # Number of iterations
}

# 3. Error handling
if np.isnan(returns).any():
    raise ValueError("returns contains NaN; clean data before fitting")

if len(returns) < 252:
    raise ValueError(f"returns has {len(returns)} obs; minimum 252 for reliable tail fit")

# 4. All functions must be deterministic with explicit seed
```

---

## 8. Testing Requirements

Each new function requires:

```python
# tests/test_mc.py
import numpy as np
import pyreto as pr

SEED = 42
RTOL = 1e-10

def test_mc_simulate_reproducibility():
    """Same seed → identical output."""
    margins = {"A": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}}}
    r1 = pr.mc.simulate("gaussian", margins, n_draws=1000, seed=SEED)
    r2 = pr.mc.simulate("gaussian", margins, n_draws=1000, seed=SEED)
    assert np.allclose(r1.to_numpy(), r2.to_numpy(), rtol=RTOL)

def test_mc_portfolio_weights():
    """Portfolio weights must sum to 1.0."""
    with pytest.raises(ValueError, match="weights sum to"):
        pr.mc.simulate_portfolio(weights=np.array([0.5, 0.3]), mc_returns=df)

def test_es_decomp_sum():
    """Percent contributions sum to 100%."""
    decomp = pr.mc.es_decomp(portfolio_returns, asset_returns, alpha=0.01)
    assert abs(sum(decomp["pct_contrib"]) - 1.0) < 1e-10

# tests/test_bootstrap.py
def test_bootstrap_block_length_positive():
    """Block length must be positive."""
    conf = pr.bootstrap.es_conf(returns, block_len=10)
    assert conf["block_len"] > 0

def test_bootstrap_confidence_interval():
    """Low < Mean < High."""
    conf = pr.bootstrap.es_conf(returns)
    assert conf["es_low"] < conf["es_mean"] < conf["es_high"]

# tests/test_loglik.py
def test_loglik_consistency():
    """loglik equals sum(log(pdf)) for simple cases."""
    returns = np.random.standard_t(5, 1000) * 0.01
    par = pr.student_t.fit(returns)
    ll_direct = pr.student_t.loglik(returns, par)
    ll_manual = np.sum(np.log(pr.student_t.pdf(returns, par) + 1e-10))
    assert np.isclose(ll_direct, ll_manual, rtol=1e-5)

def test_aic_positive():
    """AIC should be positive for well-specified models."""
    par = pr.student_t.fit(returns)
    aic = pr.student_t.aic(returns, par)
    assert aic > 0
```

---

## 9. Implementation Priority

### Phase 1: Critical (Blocks Wuji MVP)
1. ✅ `pyreto.mc.simulate()` - Monte Carlo core
2. ✅ `pyreto.mc.simulate_portfolio()` - Portfolio aggregation
3. ✅ `pyreto.bootstrap.es_conf()` - Confidence intervals
4. ✅ `loglik()` for all distributions - Model selection

### Phase 2: Important (Pro Tier Features)
5. `pyreto.mc.es_decomp()` - Tail attribution
6. `pyreto.vine.fit()` full implementation with pyvinecop
7. NIG numerical stability fixes

### Phase 3: Nice to Have
8. `alpha_stable.pdf()` FFT implementation
9. `optimal_block_length()` automatic selection
10. Additional copula families

---

## 10. Files to Modify

```
pyreto/
├── mc.py                    # IMPLEMENT: simulate, simulate_portfolio, es_decomp
├── bootstrap.py             # IMPLEMENT: blocks, es_conf, optimal_block_length  
├── vine.py                  # FIX: numpy input, pyvinecop integration
├── distributions/
│   ├── student_t.py         # ADD: loglik, aic, bic
│   ├── nig.py               # ADD: loglik, aic, bic + FIX: numerical stability
│   ├── gpd.py               # ADD: loglik, aic, bic
│   └── alpha_stable.py      # IMPLEMENT: pdf (FFT)
└── tests/
    ├── test_mc.py           # CREATE
    ├── test_bootstrap.py    # CREATE
    ├── test_loglik.py       # CREATE
    └── test_nig_stable.py   # CREATE (numerical stability tests)
```

---

## 11. Acceptance Criteria

Before considering complete:

- [ ] `pr.mc.simulate()` passes reproducibility test (same seed → identical output)
- [ ] `pr.bootstrap.es_conf()` returns valid confidence intervals (low < mean < high)
- [ ] `pr.student_t.loglik()` matches manual sum(log(pdf())) within 1e-5
- [ ] NIG fitting produces no overflow warnings on standard test data
- [ ] All tests pass with `pytest tests/ -v --tb=short`
- [ ] Performance: 50k paths × 10 assets completes in < 2 seconds
- [ ] API consistency: all fit() functions return dict with same keys
- [ ] Documentation: all functions have Google-style docstrings

---

## References

1. **PROJECT.md** - Wuji project specification
2. **JOBS_PROMPT.md** - Job orchestration requirements
3. **PYRETO_TODOS.md** - Previous tracking document
4. **backend/app/services/pyreto_service.py** - Current pyreto usage patterns
5. **backend/app/worker/steps/** - Worker implementations using stubs

---

**Build classless. Test seed-proof. Ship suckless.**
