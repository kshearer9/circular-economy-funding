"""
Pull the fashion-and-textiles and construction-and-demolition projects out of
ce_ecosystem.db by keyword match on title, abstract, technical abstract,
potential impact and GtR's research_subjects/research_topics tags.

EXPLICIT_TERMS are specific enough to stand alone. CONTEXT_PAIRS are terms too
generic to trust on their own, and only count where a second, sector-defining
word appears somewhere in the same project's text. Matched terms are kept in
the output, so every inclusion can still be checked by hand.

Writes the full dataset for each sector and a workbook for reviewing the
matches by hand. Run after ce-gtr-data's build_final_database.py, and followed
by apply_review.py.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd
from paths import CE_GTR_DATA, FULL_DATA_DIR

DB_PATH = CE_GTR_DATA / "final" / "ce_ecosystem.db"
OUT_DIR = FULL_DATA_DIR.parent

TEXT_COLUMNS = [
    "title_clean", "abstract_text_clean", "tech_abstract_text_clean",
    "potential_impact_clean", "research_subjects", "research_topics",
]

# Specific enough to count on their own.
EXPLICIT_TERMS = {
    "fashion_textiles": [
        r"fashion", r"textiles?", r"garments?", r"clothing", r"apparel",
        r"footwear", r"fashion industry", r"textile industry",
        r"clothing industry", r"textile waste", r"clothing waste",
        r"fashion waste", r"circular fashion", r"sustainable fashion",
        r"recycled clothing", r"clothes", r"workwear",
        r"apparel industry", r"clothing sector",
        # "ethical/eco/slow/green fashion" were tested and got no hits here.
    ],
    "construction_demolition": [
        r"construction and demolition", r"demolition",
        r"construction industry", r"construction sector",
        r"construction waste", r"construction material\w*",
        r"construction site\w*", r"built environment",
        r"building material\w*", r"building stock", r"buildings",
        r"civil eng\w*", r"masonry", r"brickwork",
        r"deconstruction", r"whole life carbon", r"prefabricat\w*",
        r"plasterboard", r"gypsum", r"rubble", r"asphalt",
        r"construction ops", r"circular construction", r"c&d waste",
        r"renovation",
        # Bare "construction", "building" and "housing" were too generic.
    ],
}

# (ambiguous term, required context), both to appear somewhere in the text.
CONTEXT_PAIRS = {
    "fashion_textiles": [],
    "construction_demolition": [
        (r"concrete", r"construction|building"),
        (r"cement", r"construction|building"),
        (r"aggregates?", r"construction|concrete|building"),
        (r"timber", r"construction|building"),
        (r"retrofit\w*", r"building|construction"),
        (r"refurbishment", r"building|construction|buildings"),
    ],
}


def load_previous_exclusions(xlsx_path: Path) -> dict[str, str]:
    """project_id -> exclude mark carried forward from a prior review pass, so
    re-extracting does not wipe marks already made in Excel."""
    if not xlsx_path.exists():
        return {}
    try:
        previous = pd.read_excel(xlsx_path, sheet_name="Projects")
    except (ValueError, KeyError):
        return {}
    if "exclude" not in previous.columns:
        return {}
    marked = previous[previous.exclude.notna()
                      & (previous.exclude.astype(str).str.strip() != "")]
    return dict(zip(marked.project_id, marked.exclude))


def combined_text(row: pd.Series) -> str:
    parts = [str(row[c]) for c in TEXT_COLUMNS if pd.notna(row[c])]
    return " \n ".join(parts).lower()


def match_terms(text: str, explicit: list[str],
                pairs: list[tuple[str, str]]) -> list[str]:
    found = []
    for pattern in explicit:
        if re.search(rf"\b{pattern}\b", text):
            found.append(pattern)
    for term, context in pairs:
        if (re.search(rf"\b{term}\b", text)
                and re.search(rf"\b(?:{context})\b", text)):
            found.append(f"{term} + {context}")
    return found


# Columns worth putting in front of a reviewer, full text fields included.
REVIEW_COLUMNS = [
    "project_id", "grant_reference", "title_clean", "n_terms_matched",
    "matched_terms", "exclude", "lead_funder", "lead_organisation",
    "discipline_field", "value_gbp", "start_year", "grant_category",
    "has_publication", "abstract_text_clean", "tech_abstract_text_clean",
    "potential_impact_clean", "research_subjects", "research_topics",
]

# Outcomes, institutions and authors are exported with every column.

def outcomes_for(matched_ids: set, project_outcomes: pd.DataFrame,
                 outcomes: pd.DataFrame) -> pd.DataFrame:
    links = project_outcomes[project_outcomes.project_id.isin(matched_ids)]
    return (links.merge(outcomes, on="global_outcome_id", how="left")
            .sort_values(["project_id", "global_outcome_id"]))


def institutions_for(matched_ids: set, project_institutions: pd.DataFrame,
                     institutions: pd.DataFrame) -> pd.DataFrame:
    links = project_institutions[
        project_institutions.project_id.isin(matched_ids)]
    # Keep both the link-level and registry values, they can differ.
    return (links.merge(institutions, on="institution_id", how="left",
                        suffixes=("_link", "_registry"))
            .sort_values(["project_id", "role"]))


def authors_for(matched_ids: set, outcome_authors: pd.DataFrame,
                authors: pd.DataFrame) -> pd.DataFrame:
    # project_ids is a "; "-joined string, so membership is a set intersection.
    def matched_subset(value) -> str:
        if not isinstance(value, str):
            return ""
        ids = {p.strip() for p in value.split(";")}
        return "; ".join(sorted(ids & matched_ids))

    project_ids_matched = outcome_authors.project_ids.map(matched_subset)
    sub = outcome_authors.loc[project_ids_matched != ""].copy()
    sub["project_ids_matched"] = project_ids_matched.loc[sub.index]
    # Keep both the per-record and resolved-identity values.
    return (sub.merge(authors, on="identity_id", how="left",
                      suffixes=("_record", "_identity"))
            .sort_values(["project_ids_matched", "outcome_id",
                          "author_position"]))


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(
            f"missing {DB_PATH}; run ce-gtr-data's build_final_database.py "
            f"first")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(DB_PATH)
    projects = pd.read_sql("SELECT * FROM projects", con)
    project_outcomes = pd.read_sql("SELECT * FROM project_outcomes", con)
    outcomes = pd.read_sql("SELECT * FROM outcomes", con)
    project_institutions = pd.read_sql(
        "SELECT * FROM project_institutions", con)
    institutions = pd.read_sql("SELECT * FROM institutions", con)
    outcome_authors = pd.read_sql("SELECT * FROM outcome_authors", con)
    authors = pd.read_sql("SELECT * FROM authors", con)
    con.close()

    text = projects.apply(combined_text, axis=1)

    for sector in EXPLICIT_TERMS:
        explicit = EXPLICIT_TERMS[sector]
        pairs = CONTEXT_PAIRS.get(sector, [])
        matches = text.apply(lambda t, e=explicit, p=pairs: match_terms(t, e, p))
        mask = matches.map(bool)
        subset = projects.loc[mask].copy()
        subset["matched_terms"] = matches.loc[mask].map(lambda m: "; ".join(m))
        subset["n_terms_matched"] = matches.loc[mask].map(len)
        # Single-keyword matches are the likeliest false positives, so first.
        subset = subset.sort_values(["n_terms_matched", "project_id"])
        matched_ids = set(subset.project_id)

        xlsx_path = OUT_DIR / f"{sector}_review.xlsx"
        previous_exclusions = load_previous_exclusions(xlsx_path)
        subset["exclude"] = subset.project_id.map(previous_exclusions)

        csv_path = OUT_DIR / f"{sector}.csv"
        subset.to_csv(csv_path, index=False)

        sector_outcomes = outcomes_for(matched_ids, project_outcomes, outcomes)
        sector_institutions = institutions_for(matched_ids, project_institutions,
                                               institutions)
        sector_authors = authors_for(matched_ids, outcome_authors, authors)

        sector_outcomes.to_csv(OUT_DIR / f"{sector}_outcomes.csv", index=False)
        sector_institutions.to_csv(OUT_DIR / f"{sector}_institutions.csv",
                                   index=False)
        sector_authors.to_csv(OUT_DIR / f"{sector}_authors.csv", index=False)

        review = subset[[c for c in REVIEW_COLUMNS if c in subset.columns]]
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            review.to_excel(writer, index=False, sheet_name="Projects")
            sector_outcomes.to_excel(writer, index=False, sheet_name="Outcomes")
            sector_institutions.to_excel(writer, index=False,
                                         sheet_name="Institutions")
            sector_authors.to_excel(writer, index=False, sheet_name="Authors")

        n_single = int((subset.n_terms_matched == 1).sum())
        n_excluded = int(subset.exclude.notna().sum())
        print(f"{sector:26s} {len(subset)} projects, "
              f"{len(sector_outcomes)} outcomes, {n_single} single-keyword "
              f"matches, {n_excluded} previously excluded")

    print(f"\nWritten to {OUT_DIR}")


if __name__ == "__main__":
    main()
