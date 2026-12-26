"""Stress test with fixed marginal donor values and varying latent rank association."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata
from validation.independent.evaluate import save
from validation.independent.robustness import M, R, correlation, missing_scenarios


def stress(radius, mass, draws=1000):
    missing = np.isnan(mass)
    n = missing.sum()
    if n < 2 or (~missing).sum() < 2:
        raise ValueError("Require both observed and missing rows")
    donors = np.sort(next(missing_scenarios(radius, mass))[1][missing])
    z = norm.ppf((rankdata(radius[missing]) - 0.5) / n)
    noise = np.random.default_rng(2209).normal(size=(draws, n))
    filled = np.tile(mass, (draws, 1))
    for strength in np.linspace(-1, 1, 21):
        latent = strength * z + np.sqrt(1 - strength**2) * noise
        order = latent.argsort(axis=1).argsort(axis=1)
        filled[:, missing] = donors[order]
        rho = correlation(radius, filled)
        within = correlation(radius[missing], filled[:, missing])
        low, median, high = np.quantile(rho, [0.025, 0.5, 0.975])
        yield dict(
            latent=round(float(strength), 2),
            missing_rho=np.median(within),
            low=low,
            median=median,
            high=high,
            negative_share=np.mean(rho < 0),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    df = pd.read_csv("data/udg_database_sorted.csv").dropna(subset=[R])
    save(parser.parse_args().out, list(stress(df[R].to_numpy(), df[M].to_numpy())))
