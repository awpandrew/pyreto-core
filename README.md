# Pyreto

Tail-risk modelling for non-Gaussian return series: fitted distributions, Monte Carlo simulation, block bootstrap confidence intervals, and vine copulas.

Pyreto is a small functional Python library. Distributions are modules with plain functions:

```python
import numpy as np
import pyreto as pr

returns = np.random.default_rng(0).standard_t(4, 1000) * 0.01

par = pr.student_t.fit(returns)
var_95 = pr.student_t.var(0.05, par)
es_95 = pr.student_t.es(0.05, par)
```

## Install

```bash
pip install pyreto
```

Optional vine copula support uses `pyvinecop`:

```bash
pip install "pyreto[vine]"
```

Python 3.10 or newer is required. Core dependencies are NumPy, SciPy and Polars.

## Modules

### Distributions

Each distribution module provides `fit`, `pdf`, `cdf`, `ppf`, `var`, `es`, `loglik`, `aic` and `bic`.

- `pr.student_t`: Student's t distribution.
- `pr.nig`: Normal-Inverse Gaussian distribution. Parameters are `alpha`, `beta`, `delta`, `mu`, with derived `gamma`.
- `pr.alpha_stable`: Alpha-stable distribution in the S1 parameterisation. Parameters are stability `alpha`, skewness `beta`, scale `c` and location `mu`. Expected Shortfall requires stability `alpha > 1`. `fit` uses a fast quantile estimator (not maximum likelihood), which can be biased in small samples or with extreme skew.
- `pr.gpd`: Generalised Pareto distribution for peaks-over-threshold analysis. Parameters are shape `c`, location `loc` and scale `scale`.

```python
import numpy as np
import pyreto as pr

for module in (pr.student_t, pr.nig, pr.alpha_stable):
    par = module.fit(returns)
    print(module.__name__, module.var(0.05, par), module.es(0.05, par))
```

### Monte Carlo

`pr.mc.simulate(copula, margins, n_draws, seed=..., corr_matrix=...)` supports Gaussian and t copulas, plus vine copulas when a fitted vine dictionary is supplied. It returns a Polars DataFrame with one column per asset. `pr.mc.simulate_portfolio(weights, returns)` builds portfolio returns, and `pr.mc.es_decomp(...)` decomposes Expected Shortfall by asset.

```python
import numpy as np
import pyreto as pr

margins = {
    "SPY": {"type": "student_t", "par": {"df": 4.0, "loc": 0.0, "scale": 0.01}},
    "TLT": {"type": "student_t", "par": {"df": 5.0, "loc": 0.0, "scale": 0.008}},
}
corr = np.array([[1.0, -0.3], [-0.3, 1.0]])
draws = pr.mc.simulate("gaussian", margins, n_draws=10_000, seed=42, corr_matrix=corr)
```

### Block bootstrap

`pr.bootstrap.blocks(returns, method="circular"|"stationary")` returns bootstrap paths as a Polars DataFrame of shape `(len(returns), n_draws)`. `pr.bootstrap.es_conf(...)` returns a confidence interval for Expected Shortfall. `optimal_block_length` and `politis_white` estimate a block length.

```python
conf = pr.bootstrap.es_conf(returns, alpha=0.01, n_draws=500, seed=42)
```

### Vine copulas

`pr.vine.fit(data)` fits an R-vine to a 2D array or Polars DataFrame with at least three columns. `pr.vine.simulate(vine, n_draws, seed=...)` draws correlated uniforms and `upper_tail_dependence` returns the analytic upper-tail coefficient for a pair in the first tree. If `pyvinecop` is missing, `fit` falls back to a Gaussian copula with a warning.

### Model registry

`pr.list_models()`, `pr.get_model_info(name)`, `pr.describe_model(name)` and `pr.models` expose metadata for the available distributions.

## Example

`examples/spy_analysis.py` runs a tail-risk comparison on the bundled synthetic return series `examples/example_returns.csv`:

```bash
python examples/spy_analysis.py
```

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

See `RELEASING.md` for release and PyPI access notes.

## License

MIT. See `LICENSE`.
