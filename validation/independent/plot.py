"""Visualise source multiplicity and missing data without treating rows as independent."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import ScalarFormatter
from validation.independent.research import describe


def plot(source, path):
    df = pd.read_csv(source)
    multi = df.source_papers.str.contains(";", na=False)
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.8), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.09, right=0.96, top=0.76, bottom=0.22, wspace=0.09)
    fig.text(
        0.09, 0.92, "Galaxy size and stellar mass by source count", size=20, weight="bold", color="#142a42"
    )
    fig.text(
        0.09,
        0.86,
        "Archived catalogue   /   374 of 1,031 rows have both measurements",
        size=12,
        color="#42536a",
    )
    for ax, mask, label, color in zip(
        axs, [~multi, multi], ["One source", "Multiple sources"], ["#176c81", "#a14b29"], strict=True
    ):
        sub = df[mask]
        stats = describe(sub, label)
        ax.set_axisbelow(True)
        ax.grid(True, which="major", color="#d6dfe4")
        ax.scatter(sub.effective_radius_kpc, sub.stellar_mass_solar, c=color, alpha=0.65, s=24, linewidths=0)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks([1, 2, 3, 5, 10])
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.set_title(
            f"{label}    {stats['mass_radius_pairs']} pairs    ρ = {stats['spearman']:.2f}",
            loc="left",
            size=12,
            color=color,
            pad=11,
        )
        ax.set_xlabel("Effective radius (kpc)")
        ax.spines[["top", "right"]].set_visible(False)
    axs[0].set_ylabel("Stellar mass (solar masses)")
    fig.text(
        0.09,
        0.065,
        "Spearman rank correlation. Both axes use logarithmic scales. Shared distances and selection can affect both quantities.",
        size=10,
        color="#42536a",
    )
    fig.savefig(path, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    plot(Path("data/udg_database_sorted.csv"), parser.parse_args().destination)
