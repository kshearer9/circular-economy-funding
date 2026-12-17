"""
Apply the manual review and write final versions of each sector's projects,
outcomes, institutions and authors files.

Anything put in the `exclude` column of {sector}_review.xlsx drops that project
from all four. Run after select_projects.py.
"""

from __future__ import annotations

import pandas as pd
from paths import FULL_DATA_DIR
from common import SECTORS

OUT_DIR = FULL_DATA_DIR.parent
FINAL_DIR = FULL_DATA_DIR


def excluded_project_ids(sector: str) -> set[str]:
    xlsx_path = OUT_DIR / f"{sector}_review.xlsx"
    if not xlsx_path.exists():
        raise SystemExit(f"missing {xlsx_path}; run select_projects.py "
                         f"first")
    projects = pd.read_excel(xlsx_path, sheet_name="Projects")
    if "exclude" not in projects.columns:
        raise SystemExit(f"{xlsx_path} has no `exclude` column; re-run "
                         f"select_projects.py to get one")
    marked = projects[projects.exclude.notna()
                      & (projects.exclude.astype(str).str.strip() != "")]
    return set(marked.project_id)


def drop_by_project(df: pd.DataFrame, excluded: set[str]) -> pd.DataFrame:
    return df[~df.project_id.isin(excluded)]


def drop_by_project_list(df: pd.DataFrame, excluded: set[str]) -> pd.DataFrame:
    """Drop excluded ids from the "; "-joined project_ids_matched list, and
    the row itself only if nothing survives."""
    df = df.copy()
    ids = df.project_ids_matched.fillna("").apply(
        lambda v: {p for p in v.split("; ") if p})
    surviving = ids.apply(lambda s: s - excluded)
    df["project_ids_matched"] = surviving.apply(lambda s: "; ".join(sorted(s)))
    return df[surviving.apply(bool)]


def main() -> None:
    FINAL_DIR.mkdir(parents=True, exist_ok=True)

    for sector in SECTORS:
        excluded = excluded_project_ids(sector)

        projects = drop_by_project(
            pd.read_csv(OUT_DIR / f"{sector}.csv", low_memory=False), excluded)
        outcomes = drop_by_project(
            pd.read_csv(OUT_DIR / f"{sector}_outcomes.csv", low_memory=False),
            excluded)
        institutions = drop_by_project(
            pd.read_csv(OUT_DIR / f"{sector}_institutions.csv",
                       low_memory=False), excluded)
        authors = drop_by_project_list(
            pd.read_csv(OUT_DIR / f"{sector}_authors.csv", low_memory=False),
            excluded)

        projects.to_csv(FINAL_DIR / f"{sector}_final.csv", index=False)
        outcomes.to_csv(FINAL_DIR / f"{sector}_outcomes_final.csv", index=False)
        institutions.to_csv(FINAL_DIR / f"{sector}_institutions_final.csv",
                            index=False)
        authors.to_csv(FINAL_DIR / f"{sector}_authors_final.csv", index=False)

        print(f"{sector:26s} {len(excluded):3d} excluded -> "
              f"{len(projects)} projects, {len(outcomes)} outcomes")

    print(f"\nWritten to {FINAL_DIR}")


if __name__ == "__main__":
    main()
