"""
Can UKRI's own collaboration field be used to measure collaboration?

Researchers can report a collaboration as an outcome of their project. This
checks how many projects report one, and whether those projects simply report
more of everything (two-sided Mann-Whitney U test). They do, so the network
scripts measure collaboration from shared projects and outputs instead.
"""

from __future__ import annotations

import pandas as pd
from scipy import stats
from common import SECTORS, TABLE_DIR, load_projects


def compare_reporting(projects: pd.DataFrame, label: str) -> dict:
    """Total outcomes for projects that report a collaboration against those
    that do not."""
    reports = projects.n_collaborations > 0
    with_field = projects[reports].n_outcomes
    without_field = projects[~reports].n_outcomes
    test = stats.mannwhitneyu(with_field, without_field, alternative="two-sided")
    return {
        "Sector": label,
        "N Projects": len(projects),
        "N Reporting a Collaboration": len(with_field),
        "Reporting Rate (%)": round(100 * reports.mean(), 1),
        "Median Outcomes (reporting)": with_field.median(),
        "Median Outcomes (not reporting)": without_field.median(),
        "Mean Outcomes (reporting)": round(with_field.mean(), 1),
        "Mean Outcomes (not reporting)": round(without_field.mean(), 1),
        "U": test.statistic,
        "p (two-sided)": f"{test.pvalue:.3g}",
    }


def main() -> None:
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame([compare_reporting(load_projects(key), label)
                          for key, label in SECTORS.items()])
    table.to_csv(TABLE_DIR / "collaboration_field.csv", index=False)
    for row in table.to_dict("records"):
        print(f"{row['Sector']}: {row['Reporting Rate (%)']}% of projects report a "
              f"collaboration. They average {row['Mean Outcomes (reporting)']} outcomes, "
              f"against {row['Mean Outcomes (not reporting)']} for the rest "
              f"(p={row['p (two-sided)']})")
    print(f"Written to {TABLE_DIR}")


if __name__ == "__main__":
    main()
