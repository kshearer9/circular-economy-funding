"""
What kinds of grant fund each sector? Grant and scheme types as a share of
projects, charted as the top 8 plus Other, with the full table alongside.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from common import (
    FIGURE_DIR,
    SECTORS,
    TABLE_DIR,
    composition_figure,
    composition_table,
    load_projects,
)

TOP_N_GRANT_CATEGORIES = 8


def figure_input_type_composition(by_sector: dict, out_path: Path) -> pd.DataFrame:
    """Grant and scheme category composition as a % of the sector's projects.
    Returns the full-detail table behind the figure."""
    shares = {}
    for key, label in SECTORS.items():
        shares[label] = by_sector[key].grant_category.value_counts()
    composition_figure(shares, "Grant/Scheme Type Composition by Sector",
                       out_path, "% of sector's projects",
                       collapse_n=TOP_N_GRANT_CATEGORIES, width=9)
    return composition_table(shares, "Grant Category")


def print_top_categories(table: pd.DataFrame, top_n: int = 5) -> None:
    """The most common grant categories per sector, with each one's share of
    that sector's projects and how much of it the top few account for."""
    for label in SECTORS.values():
        rows = table[table.Sector == label]
        top = rows.head(top_n)
        print(f"{label}: {len(rows)} grant categories, top {len(top)} cover "
              f"{top['%'].sum():.1f}% of projects")
        for _, row in top.iterrows():
            print(f"  {row['Grant Category']:<26} {row['N']:>4} "
                  f"({row['%']:.1f}%)")
        print()


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    by_sector = {key: load_projects(key) for key in SECTORS}

    fig_path = FIGURE_DIR / "funding_types.png"
    table = figure_input_type_composition(by_sector, fig_path)

    table_path = TABLE_DIR / "funding_types.csv"
    table.to_csv(table_path, index=False)

    print_top_categories(table)
    print(f"Written to {FIGURE_DIR} and {TABLE_DIR}")


if __name__ == "__main__":
    main()
