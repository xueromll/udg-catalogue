"""Check paper-level dependence against the frozen study without refitting the pipeline."""

import argparse
from pathlib import Path

import numpy as np
from scipy.special import betaln, gammaln, roots_jacobi
from validation.independent.evaluate import ROOT, read, save


def probability(mu, kappa, hits, n):
    """Beta-binomial probability of exactly hits successes in one paper."""
    if not 0 <= hits <= n or n < 1 or kappa <= 0:
        raise ValueError("Invalid paper counts or concentration")
    a = mu * kappa
    b = (1 - mu) * kappa
    choose = gammaln(n + 1) - gammaln(hits + 1) - gammaln(n - hits + 1)
    return np.exp(choose + betaln(a + hits, b + n - hits) - betaln(a, b))


def check(counts, kappa, prior_a, prior_b, draws):
    # Jacobi weights on [-1,1] use (1-x)^alpha (1+x)^beta.
    nodes, weights = roots_jacobi(64, prior_b - 1, prior_a - 1)
    mu = (nodes + 1) / 2
    likelihood = np.array([probability(mu, kappa, y, n) for y, n in counts])
    posterior = weights * likelihood.prod(axis=0)
    posterior /= posterior.sum()

    def mixed_extremes(p):
        # Every paper entirely right or entirely missed, with both types present.
        zero = np.array([probability(p, kappa, 0, n) for _, n in counts])
        full = np.array([probability(p, kappa, n, n) for _, n in counts])
        return (zero + full).prod(axis=0) - zero.prod(axis=0) - full.prod(axis=0)

    samples = mixed_extremes(draws)
    se = samples.reshape(-1, 100).mean(axis=1).std(ddof=1) / np.sqrt(samples.size / 100)
    held_out = []
    for i, row in enumerate(likelihood):
        train = weights * np.delete(likelihood, i, axis=0).prod(axis=0)
        held_out.append(train @ row / train.sum())
    return dict(
        kappa=kappa,
        prior_a=prior_a,
        prior_b=prior_b,
        prior_predictive=np.average(mixed_extremes(mu), weights=weights),
        posterior_predictive=posterior @ mixed_extremes(mu),
        mcmc_predictive=samples.mean(),
        batch_mcse=se,
        loo_log_score=np.log(held_out).sum(),
    ), held_out


def run(chains, destination):
    papers = [r for r in read(ROOT / "results/scores/papers.csv") if int(r["scored_slots"])]
    counts = [(int(r["tp"]), int(r["tp"]) + int(r["fn"])) for r in papers]
    scenarios = read(chains.parent / "sensitivity.csv")
    results = []
    scores = []
    with np.load(chains, allow_pickle=False) as archive:
        for i, row in enumerate(scenarios):
            draws = archive[f"scenario_{i}"]
            if draws.shape != (4, 12000) or not np.isclose(draws.mean(), float(row["mcmc_mean"])):
                raise ValueError("Chain summary mismatch")
            args = [float(row[key]) for key in ("kappa", "prior_a", "prior_b")]
            result, held_out = check(counts, *args, draws)
            if abs(result["posterior_predictive"] - result["mcmc_predictive"]) > 5 * result["batch_mcse"]:
                raise ValueError("Predictive discrepancy exceeds five Monte Carlo standard errors")
            results.append(result)
            for paper, value in zip(papers, held_out, strict=True):
                scores.append(dict(scenario=i, paper=paper["paper"], predictive_probability=value))
    destination.mkdir(parents=True, exist_ok=False)
    save(destination / "predictive.csv", results)
    save(destination / "held-out.csv", scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("chains", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run(args.chains, args.destination)
