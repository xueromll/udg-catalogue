"""Joint inference for population mean recall and within-paper correlation."""

import argparse
from pathlib import Path

import numpy as np
from scipy.special import betaln, expit, roots_jacobi
from validation.independent.bayesian import diagnostics
from validation.independent.evaluate import ROOT, read, save


def likelihood(mu, rho, hits, misses):
    # Terms constant across parameter values cancel. Last axis indexes papers.
    k = (1 - rho) / rho
    a = (mu * k)[..., None]
    b = ((1 - mu) * k)[..., None]
    return (betaln(a + hits, b + misses) - betaln(a, b)).sum(axis=-1)


def integrate(hits, misses, a, b, order=64):
    m, wm = roots_jacobi(order, 0, 0)
    r, wr = roots_jacobi(order, b - 1, a - 1)
    mu, rho = np.meshgrid((m + 1) / 2, (r + 1) / 2)
    ll = likelihood(mu, rho, hits, misses)
    mass = np.outer(wr, wm) * np.exp(ll - ll.max())
    mass /= mass.sum()
    k = (1 - rho) / rho
    zero = np.exp(betaln(k * mu, k * (1 - mu) + 5) - betaln(k * mu, k * (1 - mu)))
    full = np.exp(betaln(k * mu + 5, k * (1 - mu)) - betaln(k * mu, k * (1 - mu)))
    return dict(
        mu=(mass * mu).sum(),
        rho=(mass * rho).sum(),
        miss_all_5=(mass * zero).sum(),
        recover_all_5=(mass * full).sum(),
    )


def sample(hits, misses, a, b, seed, draws=16000, warmup=3000):
    rng = np.random.default_rng(seed)

    def log_target(z):
        mu, rho = expit(z.T)
        # Uniform prior on mu and Beta(a,b) on rho with both logit Jacobians.
        return likelihood(mu, rho, hits, misses) - np.logaddexp(0, -z) @ [1, a] - np.logaddexp(0, z) @ [1, b]

    state = np.array([[-3.0, -3.0], [-3.0, 3.0], [3.0, -3.0], [3.0, 3.0]])
    target = log_target(state)
    result = np.empty((4, draws, 2))
    for t in range(warmup + draws):
        candidate = state + rng.normal(size=state.shape) * [1.2, 1.6]
        candidate_target = log_target(candidate)
        accept = np.log(rng.random(4)) < candidate_target - target
        state[accept] = candidate[accept]
        target[accept] = candidate_target[accept]
        if t >= warmup:
            result[:, t - warmup] = expit(state)
    return result


def run(destination):
    papers = [r for r in read(ROOT / "results/scores/papers.csv") if int(r["scored_slots"])]
    hits = np.array([int(r["tp"]) for r in papers])
    misses = np.array([int(r["fn"]) for r in papers])
    output = []
    for a, b in [(1, 1), (1, 4), (4, 1), (2, 2)]:
        target = integrate(hits, misses, a, b)
        check = integrate(hits, misses, a, b, 128)
        if max(abs(target[k] - check[k]) for k in target) > 1e-6:
            raise ValueError("Quadrature unstable")
        seed = 3100 + 10 * a + b
        x = sample(hits, misses, a, b, seed)
        row = dict(rho_prior_a=a, rho_prior_b=b, seed=seed, **target)
        for index, name in enumerate(["mu", "rho"]):
            series = x[:, :, index]
            diag = diagnostics(series)
            if (
                not np.isfinite(list(diag.values())).all()
                or diag["split_rhat"] > 1.01
                or abs(series.mean() - target[name]) > 5 * diag["mean_mcse"]
            ):
                raise ValueError("Check marginal chain diagnostics")
            row[name + "_low"], row[name + "_high"] = np.quantile(series, [0.025, 0.975])
            row.update({name + "_" + k: v for k, v in diag.items()})
        output.append(row)
    save(destination, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    run(parser.parse_args().destination)
