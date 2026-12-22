"""Unit tests for Student's T distribution - validation only."""

import pytest
import numpy as np

from pyreto import student_t


class TestStudentTValidation:
    """Test Student's T input validation only (not the math)."""
    
    def test_fit_validation_empty_array(self):
        """Test that fit raises error for empty array."""
        with pytest.raises(ValueError, match="Returns cannot be empty"):
            student_t.fit([])
    
    def test_fit_validation_nan_values(self):
        """Test that fit raises error for NaN values."""
        returns = [0.01, np.nan, 0.02]
        with pytest.raises(ValueError, match="Returns must be finite"):
            student_t.fit(returns)
    
    def test_fit_validation_inf_values(self):
        """Test that fit raises error for Inf values."""
        returns = [0.01, np.inf, 0.02]
        with pytest.raises(ValueError, match="Returns must be finite"):
            student_t.fit(returns)


class TestStudentTParameterValidation:
    """Test parameter validation in Student's T functions."""
    
    def test_var_alpha_validation(self):
        """Test that var validates alpha parameter."""
        par = {'df': 5.0, 'loc': 0.0, 'scale': 0.02}
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            student_t.var(1.5, par)
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            student_t.var(-0.1, par)
    
    def test_es_alpha_validation(self):
        """Test that es validates alpha parameter."""
        par = {'df': 5.0, 'loc': 0.0, 'scale': 0.02}
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            student_t.es(1.5, par)
        
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            student_t.es(-0.1, par)


class TestStudentTES:
    """Closed-form Expected Shortfall reference tests."""

    @pytest.mark.parametrize(
        ("df", "loc", "scale", "alpha", "expected"),
        [
            (2.1, 0.0, 1.0, 0.01, -12.61587350438586),
            (3.0, 0.0, 1.0, 0.01, -7.003082036242112),
            (5.0, 0.0, 1.0, 0.01, -4.452429111817974),
            (5.0, 0.01, 0.02, 0.01, -0.0790485822363595),
            (30.0, 0.0, 1.0, 0.01, -2.8656274300911915),
        ],
    )
    def test_es_reference_values(self, df, loc, scale, alpha, expected):
        par = {"df": df, "loc": loc, "scale": scale}
        assert student_t.es(alpha, par) == pytest.approx(expected, rel=1e-10)

    def test_es_not_more_extreme_than_var(self):
        for df in (2.1, 3.0, 5.0, 30.0):
            par = {"df": df, "loc": 0.0, "scale": 1.0}
            assert student_t.es(0.05, par) <= student_t.var(0.05, par)

    def test_es_requires_finite_mean(self):
        par = {"df": 1.0, "loc": 0.0, "scale": 1.0}
        with pytest.raises(ValueError, match="df > 1"):
            student_t.es(0.05, par)
