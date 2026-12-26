import numpy as np
import pytest
from validation.independent.predictive import check, probability


def test_predictive_count_mass():
    mu = np.array([0.1, 0.4, 0.9])
    for k in [0.1, 1, 10]:
        assert np.allclose(sum(probability(mu, k, y, 10) for y in range(11)), 1)
        assert np.allclose(probability(mu, k, 1, 1), mu)
    with pytest.raises(ValueError):
        probability(mu, 1, 2, 1)


def test_two_bernoulli_papers():
    # Uniform prior, one miss and one hit give Beta(2,2).
    result, loo = check([(0, 1), (1, 1)], 1, 1, 1, np.full((4, 100), 0.5))
    assert result["prior_predictive"] == pytest.approx(1 / 3)
    assert result["posterior_predictive"] == pytest.approx(0.4)
    assert result["mcmc_predictive"] == pytest.approx(0.5)
    assert loo == pytest.approx([1 / 3, 1 / 3])
