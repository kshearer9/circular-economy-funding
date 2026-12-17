"""
Does construction and demolition receive more funding per project than fashion
and textiles (H2)? A one-sided Mann-Whitney U test with a rank-biserial effect
size, over projects with a recorded funding value.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats
from common import (
    BAR_EDGE_COLOR,
    BOX_COLOR,
    FIGURE_DIR,
    SECTORS,
    TABLE_DIR,
    load_projects,
)



def load_funded_projects(key: str) -> pd.Series:
    projects = load_projects(key)
    funded = projects[projects.funding_available == 1]
    return funded.value_gbp


def build_funding_intensity_summary(funding: dict) -> pd.DataFrame:
    rows = []
    for label, values in funding.items():
        q1, median, q3 = values.quantile([0.25, 0.5, 0.75])
        rows.append({
            "Sector": label,
            "N (funded projects)": len(values),
            "Median Funding/Project (£)": round(median),
            "Q1 (£)": round(q1),
            "Q3 (£)": round(q3),
            "IQR (£)": round(q3 - q1),
        })
    return pd.DataFrame(rows)


def test_h2(funding: dict, label_a: str, label_b: str) -> dict:
    """One-sided Mann-Whitney U with construction (label_b) as the reference
    sample, plus the rank-biserial effect size."""
    a, b = funding[label_a], funding[label_b]
    result = stats.mannwhitneyu(b, a, alternative="greater")
    n_a, n_b = len(a), len(b)
    rank_biserial_r = (2 * result.statistic) / (n_a * n_b) - 1
    return {
        "n_a": n_a, "n_b": n_b,
        "U": result.statistic,
        "p_value": result.pvalue,
        "rank_biserial_r": rank_biserial_r,
    }


def print_result(result: dict, label_a: str, label_b: str) -> None:
    print("H2: construction receives greater funding per project than fashion")
    print(f"  N: {label_a}={result['n_a']}, {label_b}={result['n_b']}")
    print(f"  Mann-Whitney U={result['U']:.1f}, p={result['p_value']:.4g}")
    print(f"  Rank-biserial r: {result['rank_biserial_r']:.3f}")
    supported = result["p_value"] < 0.05 and result["rank_biserial_r"] > 0
    print(f"  => {'SUPPORTED' if supported else 'NOT SUPPORTED'} at alpha=0.05")


def figure_funding_per_project(funding: dict, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 4.5))
    labels = list(funding.keys())
    data = [funding[label] for label in labels]
    bp = ax.boxplot(data, tick_labels=labels, patch_artist=True, widths=0.5,
                    orientation="horizontal",
                    medianprops={"color": BAR_EDGE_COLOR, "linewidth": 1.6},
                    flierprops={"markeredgecolor": BAR_EDGE_COLOR,
                               "markersize": 4, "alpha": 0.6})
    for patch, label in zip(bp["boxes"], labels):
        patch.set_facecolor(BOX_COLOR[label])
        patch.set_edgecolor(BAR_EDGE_COLOR)
        patch.set_linewidth(0.8)
    for element in ("whiskers", "caps"):
        for line in bp[element]:
            line.set_color(BAR_EDGE_COLOR)
    ax.set_xscale("log")
    ax.set_xlabel("Funding per project (£, log scale)")
    ax.set_title("Funding per Project by Sector", fontsize=16)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e0", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    label_a, label_b = SECTORS["fashion_textiles"], SECTORS["construction_demolition"]
    funding = {SECTORS[key]: load_funded_projects(key) for key in SECTORS}

    funding_summary = build_funding_intensity_summary(funding)
    funding_summary_path = TABLE_DIR / "funding_per_project.csv"
    funding_summary.to_csv(funding_summary_path, index=False)

    result = test_h2(funding, label_a, label_b)
    print_result(result, label_a, label_b)

    fig_path = FIGURE_DIR / "funding_per_project.png"
    figure_funding_per_project(funding, fig_path)
    print(f"\nWritten to {FIGURE_DIR} and {TABLE_DIR}")


if __name__ == "__main__":
    main()
