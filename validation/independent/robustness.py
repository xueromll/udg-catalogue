"""Sensitivity of the historical mass–radius association to dependence and missing mass."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata
from validation.independent.evaluate import save

R = "effective_radius_kpc"
M = "stellar_mass_solar"
D = "distance_mpc"


def correlation(x, y):
    a = rankdata(x, axis=-1)
    b = rankdata(y, axis=-1)
    a -= a.mean(axis=-1, keepdims=True)
    b -= b.mean(axis=-1, keepdims=True)
    return (a * b).sum(axis=-1) / np.sqrt((a * a).sum(axis=-1) * (b * b).sum(axis=-1))


def weighted_ranks(values, weights):
    """Weighted empirical mid-distribution with exact ties, one weight vector per draw."""
    _, index = np.unique(values, return_inverse=True)
    order = np.argsort(index)
    starts = np.r_[0, 1 + np.flatnonzero(np.diff(index[order]))]
    totals = np.add.reduceat(weights[:, order], starts, axis=1)
    return (totals.cumsum(axis=1) - totals / 2)[:, index]


def bootstrap(x, y, groups, rng, draws=4000):
    _, idx = np.unique(groups, return_inverse=True)
    results = []
    for offset in range(0, draws, 200):
        weights = rng.exponential(size=(min(200, draws - offset), idx.max() + 1))[:, idx]
        weights /= weights.sum(axis=1, keepdims=True)
        a = weighted_ranks(x, weights) - 0.5
        b = weighted_ranks(y, weights) - 0.5
        results.extend(
            (a * b * weights).sum(axis=1)
            / np.sqrt((weights * a * a).sum(axis=1) * (weights * b * b).sum(axis=1))
        )
    return np.array(results)


def distance_shifts(x, y, groups, rng, spread, draws=4000):
    _, idx = np.unique(groups, return_inverse=True)
    results = []
    for offset in range(0, draws, 200):
        factors = np.exp(rng.normal(0, spread, size=(min(200, draws - offset), idx.max() + 1)))[:, idx]
        results.extend(correlation(x * factors, y * factors**2))
    return np.asarray(results)


def missing_scenarios(radius, mass):
    """Vary only the ordering of a fixed set of empirical donor masses."""
    missing = np.flatnonzero(np.isnan(mass))
    donors = np.quantile(
        mass[~np.isnan(mass)], (np.arange(len(missing)) + 0.5) / len(missing), method="inverted_cdf"
    )
    ordered = missing[np.argsort(radius[missing])]
    for label, values in [("opposite", donors[::-1]), ("same", donors)]:
        filled = mass.copy()
        filled[ordered] = values
        yield label, filled


def summary(label, n, values):
    low, median, high = np.quantile(values, [0.025, 0.5, 0.975])
    return dict(scenario=label, rows=n, draws=len(values), low=low, median=median, high=high)


def run(data, out):
    file = data / "udg_database_sorted.csv"
    digest = json.loads((data / "run_manifest.json").read_text())["sorted_catalogue"]["sha256"]
    raw = file.read_bytes()
    if digest not in {
        hashlib.sha256(b).hexdigest() for b in (raw, raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    }:
        raise ValueError("Snapshot digest mismatch")
    df = pd.read_csv(file).dropna(subset=[R]).copy()
    if (df[[R, M, D]] <= 0).any().any():
        raise ValueError("Expected positive physical quantities")
    rng = np.random.default_rng(271226)
    observed = df.dropna(subset=[M])
    known = observed.dropna(subset=[D])
    single = observed[~observed.source_papers.str.contains(";", na=True)]
    results = []
    for label, subset, groups in [
        ("complete pairs", observed, observed.index),
        ("distance known", known, known.index),
        ("equal recorded distance", known, known[D]),
        ("single source by row", single, single.index),
        ("single source by paper", single, single.source_papers),
    ]:
        x, y = subset[R].to_numpy(), subset[M].to_numpy()
        result = summary(label, len(x), bootstrap(x, y, groups, rng))
        results.append(dict(**result, observed=correlation(x, y), groups=len(np.unique(groups))))
    x, y = known[R].to_numpy(), known[M].to_numpy()
    shifts = []
    for spread in [0.05, 0.10, 0.20]:
        for label, groups in [("independent", known.index), ("shared", known[D])]:
            shifts.append(
                dict(**summary(label, len(x), distance_shifts(x, y, groups, rng, spread)), log_sd=spread)
            )
    cases = []
    for label, filled in missing_scenarios(df[R].to_numpy(), df[M].to_numpy()):
        cases.append(dict(order=label, n=len(df), spearman=correlation(df[R].to_numpy(), filled)))
    coverage = []
    for _, rows in df.groupby(pd.qcut(df[R], 5), observed=True):
        coverage.append(
            dict(
                min_kpc=rows[R].min(),
                max_kpc=rows[R].max(),
                n=len(rows),
                with_mass=rows[M].count(),
                fraction=rows[M].notna().mean(),
            )
        )
    out.mkdir(parents=True, exist_ok=False)
    for name, items in [
        ("bootstrap", results),
        ("distance", shifts),
        ("missing", cases),
        ("coverage", coverage),
    ]:
        save(out / (name + ".csv"), items)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    run(Path("data"), parser.parse_args().out)
