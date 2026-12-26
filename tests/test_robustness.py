import numpy as np
import pytest
from scipy.stats import spearmanr
from validation.independent.robustness import (
    bootstrap,
    correlation,
    distance_shifts,
    missing_scenarios,
    weighted_ranks,
)
from validation.independent.tipping import stress


def test_ties_and_weighted_ranks():
    x = np.array([4, 2, 2, 3])
    y = np.array([9, 4, 1, 1])
    assert correlation(x, y) == pytest.approx(spearmanr(x, y).statistic)
    weights = np.array([[0.1, 0.4, 0.2, 0.3]])
    assert np.allclose(weighted_ranks(x, weights), [[0.95, 0.3, 0.3, 0.75]])
    assert np.allclose(bootstrap(x, y, np.zeros(4), np.random.default_rng(5), 201), correlation(x, y))


def test_distance_scaling():
    x = np.array([1.0, 2.0, 3.0, 4.0])
    y = np.array([1.0, 4.0, 3.0, 2.0])
    assert np.allclose(
        distance_shifts(x, y, np.zeros(4), np.random.default_rng(13), 0.5, 25), correlation(x, y)
    )


def test_donors_and_endpoints():
    x = np.arange(1.0, 11.0)
    y = np.array([1.0, np.nan, 4.0, np.nan, 7.0, np.nan, 2.0, np.nan, 9.0, np.nan])
    m = np.isnan(y)
    extremes = list(missing_scenarios(x, y))
    for _, filled in extremes:
        assert np.array_equal(y[~m], filled[~m])
        assert np.array_equal(np.sort(y[~m]), np.sort(filled[m]))
    rows = list(stress(x, y, 50))
    for i in [0, -1]:
        assert rows[i]["median"] == pytest.approx(correlation(x, extremes[i][1]))
    assert rows[0]["median"] < rows[10]["median"] < rows[-1]["median"]
    with pytest.raises(ValueError):
        list(stress(x, x))
