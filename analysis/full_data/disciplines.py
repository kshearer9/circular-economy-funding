"""
Which disciplines does the funding reach, and do the publications match?

Each project and publication has a probability for every discipline, from James
Davies-Stokes's classifier in ce-gtr-data. These are summed per sector rather
than counting only the single most likely discipline, so interdisciplinary
work is shared between its fields. Publications covers peer-reviewed ones only.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from paths import CE_GTR_DATA, FULL_DATA_DIR
from common import (
    BAR_EDGE_COLOR,
    FIGURE_DIR,
    FUNDER_DISPLAY_NAME,
    PEER_REVIEWED_SUBTYPES,
    SECTORS,
    SECTOR_COLOR,
    TABLE_DIR,
    collapse_to_top_n,
)

PROJECT_PROBS_PATH = CE_GTR_DATA / "classification" / "project_field_probabilities.csv"
PUBLICATION_PROBS_PATH = (CE_GTR_DATA / "cleaned" / "outcomes"
                          / "publication_field_probabilities.csv")

TOP_N_DISCIPLINES = 8


def composition_table(shares: dict, category_col: str) -> pd.DataFrame:
    """Every category's expected N and % of that sector's total, one row per
    sector and category. N is a fractional count, so it is rounded."""
    rows = []
    for label, counts in shares.items():
        total = counts.sum()
        for category, n in counts.sort_values(ascending=False).items():
            rows.append({
                "Sector": label,
                category_col: category,
                "N": round(n, 1),
                "%": round(100 * n / total, 1),
            })
    return pd.DataFrame(rows)


def composition_figure(shares: dict, title: str, out_path: Path, xlabel: str,
                       collapse_n: int | None = None) -> None:
    """Horizontal bar chart of a fractional-count column's composition, one
    pair of bars per category, from a {sector_label: value} dict."""
    combined_order = (pd.concat(shares.values())
                      .groupby(level=0).sum()
                      .sort_values(ascending=False))
    if collapse_n is not None and len(combined_order) > collapse_n:
        keep = set(combined_order.head(collapse_n).index) | {"Other"}
        combined_order = collapse_to_top_n(combined_order, collapse_n)
    else:
        keep = None
    categories = list(combined_order.index)[::-1]  # largest at top

    fig, ax = plt.subplots(figsize=(12, 6.5))
    bar_height = 0.35
    y = range(len(categories))
    for i, (label, color) in enumerate(SECTOR_COLOR.items()):
        counts = shares[label]
        total = counts.sum()
        if keep is not None:
            other = counts[~counts.index.isin(keep - {"Other"})].sum()
            counts = counts[counts.index.isin(keep - {"Other"})]
            if other > 0:
                counts["Other"] = other
        pct = counts.reindex(categories, fill_value=0) / total * 100
        offset = bar_height / 2 * (1 if i == 0 else -1)
        ax.barh([yi + offset for yi in y], pct, height=bar_height,
               color=color, edgecolor=BAR_EDGE_COLOR, linewidth=0.6,
               label=label)

    ax.set_yticks(list(y))
    ax.set_yticklabels(categories, rotation=0, ha="right")
    ax.set_xlabel(xlabel)
    ax.set_title(title, fontsize=16)
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e0", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def load_project_probabilities() -> pd.DataFrame:
    return pd.read_csv(PROJECT_PROBS_PATH)


def load_publication_probabilities() -> pd.DataFrame:
    probs = pd.read_csv(PUBLICATION_PROBS_PATH)
    probs["doi_norm"] = probs.doi.str.lower()
    return probs


def disciplinary_shares_inputs(probs: pd.DataFrame) -> dict[str, pd.Series]:
    """Sum each sector's projects' discipline probability rows into one
    fractional count per discipline, and print match coverage."""
    discipline_cols = [c for c in probs.columns if c != "project_id"]
    shares = {}
    for key, label in SECTORS.items():
        projects = pd.read_csv(FULL_DATA_DIR / f"{key}_final.csv", low_memory=False)
        matched = projects.merge(probs, on="project_id", how="inner")
        print(f"{label}: {len(matched)}/{len(projects)} projects matched to "
              f"the project-level probability matrix")
        shares[label] = matched[discipline_cols].sum()
    return shares


def disciplinary_shares_outputs(probs: pd.DataFrame) -> dict[str, pd.Series]:
    """Restrict each sector's outcomes to peer-reviewed publications, join on
    doi_norm against the probability matrix and sum the matched rows'
    discipline probabilities. Prints join coverage."""
    discipline_cols = [c for c in probs.columns if c not in ("doi", "doi_norm")]
    shares = {}
    for key, label in SECTORS.items():
        outcomes = pd.read_csv(FULL_DATA_DIR / f"{key}_outcomes_final.csv",
                               low_memory=False)
        peer_reviewed = outcomes[(outcomes.type == "publication")
                                 & outcomes.subtype.isin(PEER_REVIEWED_SUBTYPES)]
        matched = peer_reviewed.merge(probs, on="doi_norm", how="inner")
        print(f"{label}: {len(matched)}/{len(peer_reviewed)} peer-reviewed "
              f"publications matched to the publication-level probability "
              f"matrix ({100 * len(matched) / len(peer_reviewed):.1f}%)")
        shares[label] = matched[discipline_cols].sum()
    return shares



# A funder is shown only where it leads at least this many projects.
MIN_PROJECTS_CROSSTAB = 10
TOP_N_DISCIPLINES_CROSSTAB = 6


def funder_discipline_counts(probs: pd.DataFrame) -> tuple[dict, dict]:
    """Fractional discipline counts per funder, one frame per sector. Returns
    the counts and each funder's project count, so no percentage is reported
    without its denominator."""
    discipline_cols = [c for c in probs.columns if c != "project_id"]
    counts, project_counts = {}, {}
    for key, label in SECTORS.items():
        projects = pd.read_csv(FULL_DATA_DIR / f"{key}_final.csv", low_memory=False)
        matched = projects.merge(probs, on="project_id", how="inner")
        matched["funder"] = matched.lead_funder.map(
            lambda f: FUNDER_DISPLAY_NAME.get(f, f))
        n_by_funder = matched.funder.value_counts()
        kept = n_by_funder[n_by_funder >= MIN_PROJECTS_CROSSTAB].index
        counts[label] = matched.groupby("funder")[discipline_cols].sum().loc[kept]
        project_counts[label] = n_by_funder.loc[kept]
    return counts, project_counts


def shared_disciplines(counts: dict[str, pd.DataFrame], n: int) -> list[str]:
    """The n disciplines with the largest combined fractional count, so both
    panels share columns."""
    combined = sum(frame.sum() for frame in counts.values())
    return list(combined.sort_values(ascending=False).head(n).index)


def _row_percentages(frame: pd.DataFrame, disciplines: list[str]) -> pd.DataFrame:
    """Each funder's row as % of its own fractional total. Divides by the full
    row total, so a row need not sum to 100 across the displayed columns."""
    return frame[disciplines].div(frame.sum(axis=1), axis=0) * 100


def funder_discipline_table(counts: dict[str, pd.DataFrame], project_counts: dict,
                            disciplines: list[str]) -> pd.DataFrame:
    """Long-format crosstab, one row per sector, funder and discipline, with
    each funder's project count alongside."""
    rows = []
    for label, frame in counts.items():
        pct = _row_percentages(frame, disciplines)
        for funder in frame.index:
            for discipline in disciplines:
                rows.append({
                    "Sector": label,
                    "Funder": funder,
                    "N Projects": int(project_counts[label][funder]),
                    "Discipline": discipline,
                    "Expected N": round(frame.loc[funder, discipline], 1),
                    "% of Funder's Input": round(pct.loc[funder, discipline], 1),
                })
    return pd.DataFrame(rows)


def funder_discipline_figure(label: str, frame: pd.DataFrame, project_counts: dict,
                             disciplines: list[str], out_path: Path) -> None:
    """Annotated heatmap for a single sector, funders down and disciplines
    across, one file per sector."""
    pct = _row_percentages(frame, disciplines)
    fig, ax = plt.subplots(figsize=(9, 6.5), constrained_layout=True)
    cmap = LinearSegmentedColormap.from_list(label, ["#ffffff", SECTOR_COLOR[label]])
    ax.imshow(pct.values, cmap=cmap, vmin=0, vmax=100, aspect="auto")

    for i, funder in enumerate(pct.index):
        for j, discipline in enumerate(disciplines):
            value = pct.loc[funder, discipline]
            # White text once the cell is dark enough to swallow black.
            ax.text(j, i, f"{value:.0f}", ha="center", va="center",
                    fontsize=11, color="white" if value > 55 else BAR_EDGE_COLOR)

    ax.set_xticks(range(len(disciplines)))
    # break_long_words=False, or "Environmental" splits mid-word.
    ax.set_xticklabels(["\n".join(textwrap.wrap(d, width=11, break_long_words=False))
                        for d in disciplines], fontsize=11)
    ax.set_yticks(range(len(pct.index)))
    ax.set_yticklabels([f"{f}\n(n={project_counts[label][f]})" for f in pct.index],
                       fontsize=11)
    ax.set_title(f"Disciplinary Composition of Funded Input by Funder\n"
                 f"{label} (% of each funder's input)", fontsize=14)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)

    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)

    project_probs = load_project_probabilities()
    for name, shares, title, xlabel in (
        ("disciplines_funded", disciplinary_shares_inputs(project_probs),
         "Disciplines of funded projects", "% of sector's projects"),
        ("disciplines_published",
         disciplinary_shares_outputs(load_publication_probabilities()),
         "Disciplines of peer-reviewed publications",
         "% of sector's peer-reviewed publications"),
    ):
        composition_figure(shares, title, FIGURE_DIR / f"{name}.png", xlabel,
                           collapse_n=TOP_N_DISCIPLINES)
        composition_table(shares, "Discipline").to_csv(
            TABLE_DIR / f"{name}.csv", index=False)

    counts, project_counts = funder_discipline_counts(project_probs)
    disciplines = shared_disciplines(counts, TOP_N_DISCIPLINES_CROSSTAB)
    funder_discipline_table(counts, project_counts, disciplines).to_csv(
        TABLE_DIR / "disciplines_by_funder.csv", index=False)
    for key, label in SECTORS.items():
        funder_discipline_figure(label, counts[label], project_counts, disciplines,
                                 FIGURE_DIR / f"disciplines_by_funder_{key}.png")
    print(f"Written to {FIGURE_DIR} and {TABLE_DIR}")


if __name__ == "__main__":
    main()
