# Changelog

## 1.4.3

- Fixed `bootstrap.es_conf` draw orientation. `blocks()` returns shape `(n, n_draws)`, but `es_conf` treated rows as draws, so empirical ES and margin models operated on the wrong axis. It now transposes to `(n_draws, n)`.
- Fixed `bootstrap.es_conf` margin models `student_t` and `nig`, which failed with `attempted relative import beyond top-level package`. Narrowed exception handling, added an `n_fit_failures` count and a warning when fallback empirical ES is used.
- Made `bootstrap.politis_white` delegate to `optimal_block_length` instead of duplicating the objective function.
- Added strict Monte Carlo margin validation: unknown type, missing `type` or `par`, missing required parameters, non-numeric and non-finite values, and invalid parameter ranges now raise clear `ValueError`s before sampling.
- Added GPD (`gpd`) margins to `mc.simulate`.
- Added a `py.typed` marker and package-data entry.

## 1.4.2

- Replaced Student-t Expected Shortfall quadrature with the closed-form lower-tail expectation. The old truncation was badly wrong for low degrees of freedom (for example df=3, alpha=0.01 was -6.23 instead of -7.00) and now raises a clear error for df <= 1, where the mean does not exist.
- Fixed `mc.es_decomp` to select an exact tail subset of `ceil(alpha * n_draws)` draws (deterministic on ties) and to return `component_contrib` (`w_i * E[X_i | tail]`, summing to portfolio ES) alongside the legacy unweighted `marginal_contrib`. Documented the signed-return convention.
- Added a peaks-over-threshold contract to GPD: `fit_excesses(returns, threshold)` and `fit(returns, threshold=...)` fit exceedances with location fixed at zero. `loglik`, `aic` and `bic` share the threshold contract, count only the two free parameters (`c`, `scale`) and use the exceedance count for BIC. Added an explicit `n_params` override.
- Replaced skipped GPD and Monte Carlo tests with deterministic checks for CDF/PDF/PPF boundaries, VaR/ES consistency, t-copula joint tail dependence and NIG margins. Only the optional `pyvinecop` module test remains skipped.

## 1.4.1

- Fixed NIG `aic` and `bic` to count the four free parameters instead of five; the derived `gamma` parameter is not counted.
- Documented that `alpha_stable.fit` is a fast quantile estimator, not maximum likelihood, and can be biased in small or very skewed samples.
- Added symmetry, finite-value and unit-diagonal validation for `corr_matrix` in `mc.simulate`.
- Cleaned up test imports and runner boilerplate, restored the skipped weights-sum test, and added tests for NIG information criteria, correlation validation and version sync.

## 1.4.0

- Replaced the broken FFT-based alpha-stable PDF and CDF with SciPy's `levy_stable` S1 implementation. Distribution functions are now numerically consistent.
- Replaced the custom NIG PDF, CDF and PPF path with SciPy's `norminvgauss`, fixing PPF bracket failures and VaR/ES errors on fitted parameters.
- Fixed Expected Shortfall integration bounds for the generalised Pareto distribution.
- Aligned `pyproject.toml` and `pyreto.__version__` on the same release version.
- Removed generated summary documents, ad hoc root test scripts and old release scripts.
- Added a clean README, MIT licence, CI workflow, Trusted Publishing workflow, release notes and a test configuration.
- Moved the example analysis and bundled example returns into `examples/`.
