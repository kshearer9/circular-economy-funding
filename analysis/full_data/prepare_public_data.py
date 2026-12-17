"""
Make the three shareable files in data/ from the full dataset.

Keeps UKRI's own project and organisation records, and reduces outcomes to
counts by project and by type. Leaves out anything that names a researcher, and every record
or field that came from Scopus, Web of Science or OpenAlex.
"""

from __future__ import annotations

import pandas as pd
from paths import FULL_DATA_DIR
from common import DATA_DIR, SECTORS, standardise_org_case

PROJECT_COLUMNS = {
    "project_id": "project_id",
    "title_clean": "title",
    "lead_institution_name": "lead_organisation",
    "lead_org_type": "lead_organisation_type",
    "lead_funder": "lead_funder",
    "grant_category": "grant_category",
    "grant_reference": "grant_reference",
    "value_gbp": "value_gbp",
    "funding_available": "funding_available",
    "start_date": "start_date",
    "end_date": "end_date",
    "duration_months": "duration_months",
    "status": "status",
    "n_collaborations": "n_collaborations",
    "n_outcomes_merged": "n_outcomes",
    "matched_terms": "matched_terms",
    "gtr_url": "gtr_url",
}

ORGANISATION_COLUMNS = {
    "project_id": "project_id",
    "institution_id": "organisation_id",
    "canonical_name": "organisation",
    "org_type_registry": "organisation_type",
    "role": "role",
    "city_registry": "city",
    "country_code_registry": "country",
    "lat_registry": "lat",
    "lon_registry": "lon",
}


def select(sector: str, suffix: str, columns: dict) -> pd.DataFrame:
    full = pd.read_csv(FULL_DATA_DIR / f"{sector}{suffix}_final.csv", low_memory=False)
    if "source" in full.columns and not (full.source == "gtr").all():
        raise SystemExit(f"{sector}{suffix} holds records that are not from UKRI")
    public = full[list(columns)].rename(columns=columns)
    public.insert(0, "sector", sector)
    return public


def count_outcomes(sector: str) -> pd.DataFrame:
    outcomes = pd.read_csv(FULL_DATA_DIR / f"{sector}_outcomes_final.csv", low_memory=False)
    counts = (outcomes.groupby(["type", "subtype", "is_output"])
              .size().rename("n").reset_index())
    counts.insert(0, "sector", sector)
    return counts


def main() -> None:
    projects = pd.concat([select(s, "", PROJECT_COLUMNS) for s in SECTORS])
    # UKRI records an unpublished value as 0, which is not the same as £0.
    projects["value_gbp"] = projects.value_gbp.where(projects.funding_available == 1)
    projects["lead_organisation"] = projects.lead_organisation.map(standardise_org_case)

    organisations = pd.concat(
        [select(s, "_institutions", ORGANISATION_COLUMNS) for s in SECTORS])
    organisations["organisation"] = organisations.organisation.map(standardise_org_case)

    outcome_counts = pd.concat([count_outcomes(s) for s in SECTORS])

    DATA_DIR.mkdir(exist_ok=True)
    projects.to_csv(DATA_DIR / "projects.csv", index=False)
    organisations.to_csv(DATA_DIR / "organisations.csv", index=False)
    outcome_counts.to_csv(DATA_DIR / "outcome_counts.csv", index=False)
    print(f"{len(projects)} projects, {len(organisations)} organisation records "
          f"and {outcome_counts.n.sum()} outcomes (as counts) written to {DATA_DIR}")


if __name__ == "__main__":
    main()
