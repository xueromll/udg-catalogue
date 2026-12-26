import numpy as np
import pytest
from scipy.stats import beta
from validation.independent.bayesian import chains, diagnostics, exact


def test_one_per_cluster():
    y = np.array([1, 0, 1])
    for k in (0.1, 1, 10):
        result = exact(y, 1 - y, k, 1, 1)
        assert result["mean"] == pytest.approx(0.6)
        assert result["low"] == pytest.approx(beta.ppf(0.025, 3, 2))
        assert result["prob_above_80"] == pytest.approx(beta.sf(0.8, 3, 2))


def test_mcmc_against_symmetric_posterior():
    y = np.array([0, 8])
    x, rate = chains(y, 8 - y, 1, 1, 1, 503, draws=4000)
    assert abs(x.mean() - 0.5) < 0.02
    assert diagnostics(x)["split_rhat"] < 1.01
    assert 0.2 < rate < 0.8
