# Changelog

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
