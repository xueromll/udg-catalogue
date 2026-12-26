"""Paper-clustered beta-binomial sensitivity analysis of frozen central-value recall."""

import argparse
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.special import betainc, betaln, expit, logsumexp
from validation.independent.evaluate import ROOT, read, save


def coefficients(counts, k):
    # (k*x) rising factorial expanded into positive powers of x.
    result = np.array([1.0])
    for n in counts:
        for j in range(n):
            result = np.convolve(result, [j, k])
            result /= result.sum()
    return result


def exact(y, miss, k, a, b):
    # Expand numerator factors separately in p and (1-p). Denominators are constant.
    hits = coefficients(y, k)
    misses = coefficients(miss, k)
    i, j = np.nonzero(np.outer(hits, misses))
    alpha, beta = i + a, j + b
    logw = np.log(hits[i]) + np.log(misses[j]) + betaln(alpha, beta)
    w = np.exp(logw - logsumexp(logw))

    def cdf(x):
        return w @ betainc(alpha, beta, x)

    def quantile(q):
        return brentq(lambda x: cdf(x) - q, 0, 1)

    return dict(
        mean=w @ (alpha / (alpha + beta)),
        low=quantile(0.025),
        median=quantile(0.5),
        high=quantile(0.975),
        prob_above_80=1 - cdf(0.8),
    )


def chains(y, miss, k, a, b, seed, draws=12000, warmup=2000):
    # Logit random walk with the Jacobian included in the prior.
    rng = np.random.default_rng(seed)

    def log_density(z):
        p = k * expit(z[:, None])
        q = k * expit(-z[:, None])
        likelihood = (betaln(p + y, q + miss) - betaln(p, q)).sum(axis=1)
        return likelihood - a * np.logaddexp(0, -z) - b * np.logaddexp(0, z)

    z = np.array([-4.0, -1.0, 1.0, 4.0])
    density = log_density(z)
    samples = np.empty((4, draws))
    accepted = 0
    for t in range(draws + warmup):
        proposed = z + rng.normal(0, 1.8, 4)
        proposal = log_density(proposed)
        take = np.log(rng.random(4)) < proposal - density
        z[take] = proposed[take]
        density[take] = proposal[take]
        if t >= warmup:
            accepted += take.sum()
            samples[:, t - warmup] = expit(z)
    return samples, accepted / samples.size


def diagnostics(x):
    split = x.reshape(2 * len(x), -1)
    n = split.shape[1]
    within = split.var(axis=1, ddof=1).mean()
    rhat = np.sqrt((n - 1) / n + split.mean(axis=1).var(ddof=1) / within)
    batches = x.reshape(-1, 100).mean(axis=1)
    mcse = batches.std(ddof=1) / np.sqrt(len(batches))
    return dict(mcmc_mean=x.mean(), split_rhat=rhat, mean_mcse=mcse, batch_ess=x.var(ddof=1) / mcse**2)


def run(out):
    rows = [r for r in read(ROOT / "results/scores/papers.csv") if int(r["scored_slots"])]
    y = np.array([int(r["tp"]) for r in rows])
    miss = np.array([int(r["fn"]) for r in rows])
    out.mkdir(parents=True, exist_ok=False)
    results = []
    draws = {}
    for index, (k, a, b) in enumerate(
        [(1, 1, 1), (0.1, 1, 1), (10, 1, 1), (1, 0.5, 0.5), (1, 2, 2), (1, 4, 1)]
    ):
        target = exact(y, miss, k, a, b)
        seed = 1749 + index
        x, acceptance = chains(y, miss, k, a, b, seed)
        draws[f"scenario_{index}"] = x
        diag = diagnostics(x)
        if diag["split_rhat"] > 1.01 or abs(diag["mcmc_mean"] - target["mean"]) > 5 * diag["mean_mcse"]:
            raise ValueError("Check chains before interpreting estimates")
        results.append(
            dict(kappa=k, prior_a=a, prior_b=b, seed=seed, **target, **diag, acceptance=acceptance)
        )
    save(out / "sensitivity.csv", results)
    save(
        out / "omit-paper.csv",
        [
            dict(omitted=r["paper"], **exact(np.delete(y, i), np.delete(miss, i), 1, 1, 1))
            for i, r in enumerate(rows)
        ],
    )
    np.savez_compressed(out / "chains.npz", **draws)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    run(parser.parse_args().destination)
