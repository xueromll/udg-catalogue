import numpy as np
import pytest
from validation.independent.dependence import integrate, sample


def test_singletons_do_not_identify_correlation():
    y = np.array([1, 0, 1])
    result = integrate(y, 1 - y, 1, 4)
    assert result["rho"] == pytest.approx(0.2)
    assert result["mu"] == pytest.approx(0.6)


def test_swapped_outcomes():
    a = np.array([0, 6, 4])
    b = np.array([3, 0, 0])
    left = integrate(a, b, 1, 1)
    right = integrate(b, a, 1, 1)
    assert left["mu"] + right["mu"] == pytest.approx(1)
    assert left["rho"] == pytest.approx(right["rho"])
    assert left["miss_all_5"] == pytest.approx(right["recover_all_5"])
    x = sample(a, b, 1, 1, 126, draws=5000, warmup=500)
    assert x.mean(axis=(0, 1)) == pytest.approx([left["mu"], left["rho"]], abs=0.025)
