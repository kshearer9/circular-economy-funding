"""
Who funds each sector? The share of projects led by each funder, and what each
one has awarded, over the top 10 funders per sector.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from common import (
    BAR_EDGE_COLOR,
    FIGURE_DIR,
    FUNDER_DISPLAY_NAME,
    SECTORS,
    SECTOR_COLOR,
    TABLE_DIR,
    load_projects,
)

TOP_N_FUNDERS = 10  # shared cutoff for both the figure and the table


def modal_grant_type(group: pd.DataFrame) -> str:
    """The funder's most common grant category and its share of that funder's
    projects, e.g. "Standard Grant (78%)"."""
    counts = group.grant_category.value_counts()
    if counts.empty:
        return ""
    share = 100 * counts.iloc[0] / len(group)
    return f"{counts.index[0]} ({share:.0f}%)"


def build_table_funder_summary(by_sector: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for key, label in SECTORS.items():
        projects = by_sector[key].copy()
        projects["lead_funder"] = projects.lead_funder.replace(FUNDER_DISPLAY_NAME)

        # Denominator excludes rows with no recorded lead_funder.
        funder_counts = projects.lead_funder.value_counts()
        total_projects = funder_counts.sum()
        top_funders = funder_counts.head(TOP_N_FUNDERS).index

        for funder in top_funders:
            group = projects[projects.lead_funder == funder]
            funded = group[group.funding_available == 1]
            rows.append({
                "Sector": label,
                "Funder": funder,
                "N Projects": len(group),
                "% of Sector's Projects": round(100 * len(group) / total_projects, 1),
                "Total Funding (£)": int(funded.value_gbp.sum()),
                "Median Funding (£)": (int(funded.value_gbp.median())
                                       if len(funded) else None),
                "N Missing Funding": len(group) - len(funded),
                "Modal Grant Type": modal_grant_type(group),
            })
    return pd.DataFrame(rows)


def figure_funder_frequency(by_sector: dict[str, pd.DataFrame],
                            out_path: Path) -> None:
    """Horizontal grouped bar of the top funders by % of the sector's
    projects, with the rest collapsed into 'Other'."""
    shares = {}
    for key, label in SECTORS.items():
        funders = by_sector[key].lead_funder.replace(FUNDER_DISPLAY_NAME)
        shares[label] = funders.value_counts()

    combined = (pd.concat(shares.values()).groupby(level=0).sum()
               .sort_values(ascending=False))
    if len(combined) > TOP_N_FUNDERS:
        keep = set(combined.head(TOP_N_FUNDERS).index)
    else:
        keep = set(combined.index)

    categories = [c for c in combined.index if c in keep][::-1]
    other_totals = {label: counts[~counts.index.isin(keep)].sum()
                    for label, counts in shares.items()}
    if any(other_totals.values()):
        categories = ["Other"] + categories

    fig, ax = plt.subplots(figsize=(11, max(3.5, 0.45 * len(categories) + 1.5)))
    bar_height = 0.35
    y = range(len(categories))
    for i, (label, color) in enumerate(SECTOR_COLOR.items()):
        counts = shares[label]
        total = counts.sum()
        pct = []
        for c in categories:
            if c == "Other":
                pct.append(100 * other_totals[label] / total)
            else:
                pct.append(100 * counts.get(c, 0) / total)
        offset = bar_height / 2 * (1 if i == 0 else -1)
        ax.barh([yi + offset for yi in y], pct, height=bar_height,
               color=color, edgecolor=BAR_EDGE_COLOR, linewidth=0.6, label=label)

    ax.set_yticks(list(y))
    ax.set_yticklabels(categories, rotation=0, ha="right")
    ax.set_xlabel("% of sector's projects, by lead funder")
    ax.set_title("Who funds circular economy research in each sector", fontsize=16)
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e0", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def _format_gbp(value: float) -> str:
    """A funding total as a readable £M or £k string."""
    if value >= 1e6:
        return f"£{value / 1e6:.1f}M"
    return f"£{value / 1e3:.0f}k"


def print_top_funders(table: pd.DataFrame, by_sector: dict[str, pd.DataFrame],
                      top_n: int = 5) -> None:
    """The largest funders per sector by project count, with each one's share
    of the sector's projects and what it has awarded."""
    pct_col = "% of Sector's Projects"
    for key, label in SECTORS.items():
        n_funders = by_sector[key].lead_funder.nunique()
        rows = table[table.Sector == label].head(top_n)
        print(f"{label}: {n_funders} funders, top {len(rows)} cover "
              f"{rows[pct_col].sum():.1f}% of projects")
        for _, row in rows.iterrows():
            print(f"  {row['Funder']:<16} {row['N Projects']:>3} projects "
                  f"({row[pct_col]:.1f}%), "
                  f"{_format_gbp(row['Total Funding (£)'])} awarded")
        print()


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    by_sector = {key: load_projects(key) for key in SECTORS}

    fig_path = FIGURE_DIR / "funders.png"
    figure_funder_frequency(by_sector, fig_path)

    table = build_table_funder_summary(by_sector)
    table_path = TABLE_DIR / "funders.csv"
    table.to_csv(table_path, index=False)

    print_top_funders(table, by_sector)
    print(f"Written to {FIGURE_DIR} and {TABLE_DIR}")


if __name__ == "__main__":
    main()
