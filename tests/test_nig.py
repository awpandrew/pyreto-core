"""Unit tests for Normal-Inverse Gaussian (NIG) distribution - validation only."""

import pytest
import numpy as np

from pyreto import nig


class TestNIGValidation:
    """Test NIG input validation only (not the math)."""
    
    def test_fit_validation_empty_array(self):
        """Test that fit raises error for empty array."""
        with pytest.raises(ValueError, match="Returns cannot be empty"):
            nig.fit([])
    
    def test_fit_validation_nan_values(self):
        """Test that fit raises error for NaN values."""
        returns = [0.01, np.nan, 0.02]
        with pytest.raises(ValueError, match="Returns must be finite"):
            nig.fit(returns)
    
    def test_fit_validation_inf_values(self):
        """Test that fit raises error for Inf values."""
        returns = [0.01, np.inf, 0.02]
        with pytest.raises(ValueError, match="Returns must be finite"):
            nig.fit(returns)


class TestNIGParameterValidation:
    """Test parameter validation in NIG functions."""
    
    def test_var_alpha_validation(self):
        """Test that var validates alpha parameter."""
        par = {'alpha': 2.0, 'beta': 0.1, 'delta': 1.0, 'mu': 0.0, 'gamma': 1.995}
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            nig.var(1.5, par)
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            nig.var(-0.1, par)
    
    def test_es_alpha_validation(self):
        """Test that es validates alpha parameter."""
        par = {'alpha': 2.0, 'beta': 0.1, 'delta': 1.0, 'mu': 0.0, 'gamma': 1.995}
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            nig.es(1.5, par)
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            nig.es(-0.1, par)


def test_aic_bic_count_free_parameters():
    """NIG information criteria count four free parameters, not derived gamma."""
    rng = np.random.default_rng(7)
    returns = rng.normal(0.0, 0.01, 40)
    par = {"alpha": 2.0, "beta": 0.1, "delta": 1.0, "mu": 0.0, "gamma": 1.995}
    ll = nig.loglik(returns, par)

    assert nig.aic(returns, par) == pytest.approx(2 * 4 - 2 * ll)
    assert nig.bic(returns, par) == pytest.approx(4 * np.log(len(returns)) - 2 * ll)
