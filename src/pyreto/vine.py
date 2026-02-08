"""R-vine copula modelling (ctypes wrapper for pyvinecop C++ backend)."""

from typing import List, Dict, Any, Optional, Tuple, Union

import numpy as np
import polars as pl
from scipy import stats


def fit(data: Union[np.ndarray, pl.DataFrame],
        family_set: List[str] = None,
        method: str = "mle",
        selcrit: str = "aic",
        threshold: float = 0.0) -> Dict[str, Any]:
    """
    Fit an R‑vine to data (assets in columns) via AIC family selection.

    Parameters
    ----------
    data : np.ndarray or pl.DataFrame
        Assets in columns; must have ≥3 columns, none constant.
        Can be raw returns (will be converted to pseudo-observations) 
        or uniform marginals [0,1] already.
    family_set : List[str], optional
        Copula families to consider. Default ["gumbel", "joe", "t"].
    method : str
        Estimation method (only "mle" supported).
    selcrit : str
        Family selection criterion: "aic", "bic", or "loglik" (default: "aic").
    threshold : float
        Threshold for independence test (0 = test all pairs).

    Returns
    -------
    dict (VineDict)
        {
            "type": "vine",
            "vine_type": "R-vine",
            "n_assets": int,
            "n_trees": int,
            "trees": List[TreeDict],
            "families": Dict[str, str],
            "params": Dict[str, np.ndarray],
            "loglik": float,
            "aic": float,
            "bic": float,
            "pseudo_obs": np.ndarray,
        }

    Raises
    ------
    ValueError
        If data has <3 columns or any column is constant.
    """
    if family_set is None:
        family_set = ["gumbel", "joe", "t"]

    # Normalize input to numpy array
    if isinstance(data, pl.DataFrame):
        x = data.to_numpy()
        col_names = data.columns
    elif isinstance(data, np.ndarray):
        x = data
        col_names = [f"asset_{i}" for i in range(x.shape[1])]
    else:
        x = np.asarray(data, dtype=float)
        col_names = [f"asset_{i}" for i in range(x.shape[1])]

    if x.ndim != 2:
        raise ValueError("data must be 2-dimensional")
    if x.shape[1] < 3:
        raise ValueError("data must have at least 3 columns")

    n_assets = x.shape[1]

    for i in range(n_assets):
        if np.allclose(x[:, i], x[0, i]):
            raise ValueError(f"column '{col_names[i]}' is constant")

    try:
        import pyvinecop as pv
        HAS_PYVINECOP = True
    except ImportError:
        HAS_PYVINECOP = False

    if not HAS_PYVINECOP:
        # Fallback: Gaussian copula with warning
        import warnings
        warnings.warn("pyvinecopulib not installed, falling back to Gaussian copula")
        return _fit_gaussian_fallback(x, col_names)

    fam_map = {n.lower(): getattr(pv.BicopFamily, n) for n in
               ["indep", "gaussian", "student", "clayton", "gumbel", "frank", "joe"]}

    controls = pv.FitControlsVinecop(
        family_set=[fam_map[f.lower()] for f in family_set if f.lower() in fam_map],
        parametric_method=method,
        selection_criterion=selcrit,
        threshold=threshold,
    )
    vc = pv.Vinecop(x, controls=controls)

    # Build family and param dictionaries
    families = {}
    params = {}
    for t, tree in enumerate(range(vc.dim - 1)):
        for k in range(vc.nedges):
            e = vc.get_edge(t, k)
            edge_id = f"{e.indices[0]}_{e.indices[1]}"
            families[edge_id] = e.copula.family_name
            params[edge_id] = e.copula.parameters if e.copula.parameters.size else np.array([0.0])

    return {
        "type": "vine",
        "vine_type": "R-vine",
        "n_assets": vc.dim,
        "n_trees": vc.dim - 1,
        "trees": [
            {
                "tree_id": t,
                "edges": [
                    {
                        "i": int(e.indices[0]),
                        "j": int(e.indices[1]),
                        "family": e.copula.family_name,
                        "theta": float(e.copula.parameters[0]) if e.copula.parameters.size else 0.0,
                        "tau": float(e.copula.tau),
                    }
                    for e in (vc.get_edge(t, k) for k in range(vc.nedges))
                ]
            }
            for t in range(vc.dim - 1)
        ],
        "families": families,
        "params": params,
        "npars": vc.npars,
        "aic": vc.aic,
        "bic": vc.bic,
        "loglik": vc.loglik,
        "pseudo_obs": x,
    }


def _fit_gaussian_fallback(x: np.ndarray, col_names: List[str]) -> Dict[str, Any]:
    """
    Fallback Gaussian copula when pyvinecop is not available.
    
    Returns a vine-like structure with single tree containing Gaussian edges.
    """
    n_assets = x.shape[1]
    
    # Convert to pseudo-observations if needed (rank-based)
    # Check if data is already uniform [0,1]
    if not (np.all(x >= 0) and np.all(x <= 1)):
        # Convert to pseudo-observations using ranks
        from scipy.stats import rankdata
        pseudo_obs = np.zeros_like(x)
        for i in range(n_assets):
            pseudo_obs[:, i] = rankdata(x[:, i]) / (len(x) + 1)
    else:
        pseudo_obs = x
    
    # Compute correlation matrix
    # Transform uniforms to normals via inverse CDF
    from scipy.stats import norm
    z_scores = norm.ppf(np.clip(pseudo_obs, 1e-10, 1 - 1e-10))
    corr_matrix = np.corrcoef(z_scores.T)
    
    # Create a simple vine structure with all pairs in tree 0
    edges = []
    families = {}
    params = {}
    for i in range(n_assets - 1):
        for j in range(i + 1, n_assets):
            rho = corr_matrix[i, j]
            edge_id = f"{i}_{j}"
            edges.append({
                "i": i,
                "j": j,
                "family": "gaussian",
                "theta": rho,
                "tau": 2 * np.arcsin(rho) / np.pi,  # Kendall's tau for Gaussian
            })
            families[edge_id] = "gaussian"
            params[edge_id] = np.array([rho])
    
    return {
        "type": "vine",
        "vine_type": "R-vine",
        "n_assets": n_assets,
        "n_trees": 1,
        "trees": [{"tree_id": 0, "edges": edges}],
        "families": families,
        "params": params,
        "npars": n_assets * (n_assets - 1) // 2,
        "aic": np.nan,
        "bic": np.nan,
        "loglik": np.nan,
        "pseudo_obs": pseudo_obs,
        "_fallback": True,
    }


def simulate(vine_dict: Dict[str, Any],
             n_draws: int = 10_000,
             seed: Optional[int] = None) -> np.ndarray:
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
    if n_draws <= 0:
        raise ValueError("n_draws must be positive")

    # Check if this is a fallback Gaussian copula
    if vine_dict.get("_fallback", False):
        return _simulate_gaussian_fallback(vine_dict, n_draws, seed)

    try:
        import pyvinecop as pv
        HAS_PYVINECOP = True
    except ImportError:
        HAS_PYVINECOP = False

    if not HAS_PYVINECOP:
        return _simulate_gaussian_fallback(vine_dict, n_draws, seed)

    dim = vine_dict.get("n_assets", len(vine_dict["trees"][0]["edges"]) + 1)
    structure = pv.RVineStructure.simulate(dim)

    pair_copulas = [[None for _ in range(dim - t - 1)] for t in range(dim - 1)]
    for t, tree in enumerate(vine_dict["trees"]):
        for e in tree["edges"]:
            fam = getattr(pv.BicopFamily, e["family"].lower(), pv.BicopFamily.indep)
            pc = pv.Bicop(family=fam, parameters=[e["theta"]])
            pair_copulas[t][e["i"] - (t + 1)] = pc

    vc = pv.Vinecop(structure, pair_copulas)
    u = vc.simulate(n_draws, seed=seed)

    return u


def _simulate_gaussian_fallback(vine_dict: Dict[str, Any],
                                 n_draws: int,
                                 seed: Optional[int] = None) -> np.ndarray:
    """
    Simulate from Gaussian copula (fallback when pyvinecop not available).
    """
    rng = np.random.default_rng(seed)
    n_assets = vine_dict["n_assets"]
    
    # Extract correlation matrix from edges
    corr_matrix = np.eye(n_assets)
    for edge in vine_dict["trees"][0]["edges"]:
        i, j = edge["i"], edge["j"]
        rho = edge["theta"]
        corr_matrix[i, j] = rho
        corr_matrix[j, i] = rho
    
    # Cholesky decomposition
    try:
        L = np.linalg.cholesky(corr_matrix)
    except np.linalg.LinAlgError:
        corr_matrix = corr_matrix + np.eye(n_assets) * 1e-6
        L = np.linalg.cholesky(corr_matrix)
    
    # Generate correlated normals and convert to uniforms
    uncorrelated = rng.standard_normal((n_draws, n_assets))
    correlated = uncorrelated @ L.T
    uniforms = stats.norm.cdf(correlated)
    
    return uniforms


def upper_tail_dependence(vine_dict: Dict[str, Any],
                          pair: Tuple[str, str]) -> float:
    """
    Compute analytical λ_U for a given pair.

    Parameters
    ----------
    vine_dict : dict
        Vine specification from fit().
    pair : Tuple[str, str]
        Pair of asset names, e.g. ("SPY", "VIX").

    Returns
    -------
    float
        Upper tail dependence λ_U in [0, 1].
    """
    import scipy.stats as stats

    i, j = (int(p.split("_")[1]) if p.startswith("asset_") else None for p in pair)
    if i is None or j is None:
        return 0.0

    for edge in vine_dict["trees"][0]["edges"]:
        if {edge["i"], edge["j"]} == {i, j}:
            fam, theta = edge["family"].lower(), edge["theta"]

            # Gumbel tail dependence
            if fam == "gumbel" and theta >= 1:
                return 2.0 - 2.0  ** (1.0 / theta)

            # Student‑t tail dependence (simplified)
            if fam == "student":
                rho = theta
                if abs(rho) < 1.0:
                    return 2.0 * stats.t.cdf(
                        -np.sqrt(3 * (1 - rho) / (1 + rho)), df=4
                    )

            return 0.0

    return 0.0
