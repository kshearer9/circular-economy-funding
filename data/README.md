# Data

A project in both sectors appears once for each, so use `sector` and `project_id` together.

## projects.csv

One row per project in each sector.

| Column | Meaning |
|---|---|
| `sector` | `fashion_textiles` or `construction_demolition` |
| `project_id`, `grant_reference`, `gtr_url` | UKRI identifiers and link |
| `title` | Project title |
| `lead_organisation`, `lead_organisation_type` | Who leads it |
| `lead_funder`, `grant_category` | Who funds it and the type of grant |
| `value_gbp` | Funding in pounds, blank where UKRI does not give a value |
| `funding_available` | 1 if there is a funding value, otherwise 0 |
| `start_date`, `end_date`, `duration_months`, `status` | Timing |
| `n_collaborations` | Collaborations the researchers reported to UKRI |
| `n_outcomes` | All outcomes linked to the project, from every source |
| `matched_terms` | Keywords that placed it in the sector, written as search patterns |

## organisations.csv

One row per organisation on each project, with its `role` (lead or participant). Locations are for the town or city, and are blank where the organisation could not be matched to the [Research Organization Registry](https://ror.org). Universities are matched far more often than companies.

## outcome_counts.csv

The number of outcomes (`n`) of each `type` and `subtype`. `is_output` is 1 for research outputs and 0 for other activity, such as collaborations and further funding.

## uk_boundary.geojson

Outline of the UK from Natural Earth (1:50m).

## Source and licence

Projects and organisations are from UKRI's Gateway to Research, under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Outcome counts also include outputs found through OpenAlex, Scopus and Web of Science. Investigator names and project descriptions have been left out.
