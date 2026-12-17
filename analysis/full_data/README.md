# Scripts that need the full dataset

These cannot be run from this repository alone. They use publication and author records from Scopus and Web of Science, which cannot be shared, and a project database built in a separate repository (`ce-gtr-data`).

| Script | What it does |
|---|---|
| `select_projects.py` | Finds each sector's projects by keyword |
| `apply_review.py` | Removes the matches rejected by hand |
| `prepare_public_data.py` | Makes the shareable files in `data/` |
| `author_network.py` | Tests whether researchers collaborate more in one sector |
| `disciplines.py` | Compares the disciplines funded and published |

`paths.py` sets where they look for the data. Override it with the `CE_FULL_DATA` and `CE_GTR_DATA` environment variables.

**Permutation tests.** The published p-values are those reported in the thesis, where both collaboration tests were run together. That shuffle included 21 projects from other sectors that share an output with these ones. Running `organisation_network.py` on its own shuffles only the projects in the two sectors, so it gives p = .638 rather than .642. The conclusion is the same.
