"""
Do researchers collaborate more in construction and demolition than in fashion
and textiles (H3b)? Authors are linked when they share an output. The test is
repeated on peer-reviewed publications alone, which tend to have longer author
lists. Takes several minutes.
"""

from __future__ import annotations

import re

import matplotlib.pyplot as plt
import pandas as pd
from paths import FULL_DATA_DIR
from common import (
    BAR_EDGE_COLOR,
    BOX_COLOR,
    FIGURE_DIR,
    PEER_REVIEWED_SUBTYPES,
    SECTORS,
    TABLE_DIR,
)
from network_tests import (
    build_network,
    jackknife_lower_bound,
    make_group_stats,
    network_stats,
    permutation_test,
    print_verdict,
    results_table,
)

HYPOTHESIS = "H3b (author network)"


def load_authors(key: str) -> pd.DataFrame:
    """One row per author per output, with `output` identifying the same paper
    across the databases it was found in."""
    authors = pd.read_csv(FULL_DATA_DIR / f"{key}_authors_final.csv", low_memory=False)
    authors = authors[~authors.canonical_name.str.contains('"', na=False)].copy()
    authors["output"] = authors.global_outcome_id.where(
        authors.global_outcome_id.notna(),
        "native:" + authors.outcome_id.astype(str))
    return authors


def load_project_ids(key: str) -> set:
    return set(pd.read_csv(FULL_DATA_DIR / f"{key}_final.csv",
                           usecols=["project_id"]).project_id)


def peer_reviewed_only(key: str, authors: pd.DataFrame) -> pd.DataFrame:
    outcomes = pd.read_csv(FULL_DATA_DIR / f"{key}_outcomes_final.csv",
                           usecols=["global_outcome_id", "subtype"])
    keep = outcomes[outcomes.subtype.isin(PEER_REVIEWED_SUBTYPES)].global_outcome_id
    return authors[authors.global_outcome_id.isin(keep.dropna())]


def run_test(authors_by_sector: dict, projects_by_sector: dict) -> tuple:
    """The permutation test inputs, leaving out projects in both sectors. The
    shuffle also includes a few projects from other sectors that share an
    output with these ones, as in the original analysis."""
    ft, cd = SECTORS
    shared = projects_by_sector[ft] & projects_by_sector[cd]

    authors_by_output = {}
    outputs_by_project = {}
    for authors in authors_by_sector.values():
        for output, group in authors.groupby("output"):
            authors_by_output.setdefault(output, set()).update(group.identity_id)
            for ids in group.project_ids.dropna().astype(str):
                for pid in re.split(r"[;,|]", ids):
                    if pid.strip() and pid.strip() not in shared:
                        outputs_by_project.setdefault(pid.strip(), set()).add(output)

    groups = {pid: {o: authors_by_output[o] for o in outputs}
              for pid, outputs in outputs_by_project.items()}
    sector_projects = {key: projects_by_sector[key] - shared for key in SECTORS}
    all_projects = sector_projects[ft] | sector_projects[cd] | set(groups)
    return make_group_stats(groups), sector_projects, all_projects


def figure_coauthors(coauthors: dict, out_path) -> None:
    fig, ax = plt.subplots(figsize=(11, 4.5))
    labels = list(coauthors)
    boxes = ax.boxplot(list(coauthors.values()), tick_labels=labels,
                       patch_artist=True, widths=0.5, orientation="horizontal",
                       medianprops={"color": BAR_EDGE_COLOR, "linewidth": 1.6},
                       flierprops={"markeredgecolor": BAR_EDGE_COLOR,
                                   "markersize": 4, "alpha": 0.6})
    for patch, label in zip(boxes["boxes"], labels):
        patch.set_facecolor(BOX_COLOR[label])
        patch.set_edgecolor(BAR_EDGE_COLOR)
    ax.set_xscale("log")
    ax.set_xlabel("Authors per output (log scale)")
    ax.set_title("Authors per output by sector", fontsize=16)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e0", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    authors = {key: load_authors(key) for key in SECTORS}
    projects = {key: load_project_ids(key) for key in SECTORS}

    rows, coauthors = [], {}
    for key, label in SECTORS.items():
        groups = [g.unique() for _, g in authors[key].groupby("output").identity_id]
        s = network_stats(build_network(groups))
        coauthors[label] = pd.Series([len(g) for g in groups])
        rows.append({
            "Sector": label,
            "N Authors": s["n_nodes"],
            "Connected (%)": s["pct_connected"],
            "Network Density": s["density"],
            "Avg Degree": s["avg_degree"],
            "Median Authors/Output": coauthors[label].median(),
            "Mean Authors/Output": round(coauthors[label].mean(), 2),
        })
    pd.DataFrame(rows).to_csv(TABLE_DIR / "author_network.csv", index=False)
    figure_coauthors(coauthors, FIGURE_DIR / "authors_per_output.png")

    group_stats, sector_projects, all_projects = run_test(authors, projects)
    test = permutation_test(group_stats, sector_projects, all_projects)
    jackknife = jackknife_lower_bound(group_stats, sector_projects)
    results_table(HYPOTHESIS, test, jackknife).to_csv(
        TABLE_DIR / "author_network_test.csv", index=False)
    print_verdict(HYPOTHESIS, test)

    peer_reviewed = {key: peer_reviewed_only(key, authors[key]) for key in SECTORS}
    print_verdict("H3b, peer-reviewed publications only",
                  permutation_test(*run_test(peer_reviewed, projects)))


if __name__ == "__main__":
    main()
