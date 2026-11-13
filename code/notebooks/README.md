# Notebooks (`code/notebooks/`)

Read-only: they load results with `code/libs/`, display them and print the
numbers quoted in the paper. They write no files; the figures and tables are
saved by the scripts in `code/scripts/` (see the top-level README).

| Notebook | Content |
|---|---|
| `1_country_indices` | Exploration of the country indices, clusters and correlations (`build_country_indices.py`) |
| `2_target_demographics_validation` | Validation of the inferred demographics of the targeted authors, with the paper's paragraph |
| `3_respondents_descriptives` | Participants: sample descriptives quoted in the paper |
| `4_cultural_values_respondents` | Coverage of the cultural values in the analytical sample (SI table) |
| `5_multiple_testing` | Benjamini–Hochberg correction of Figure 3 (`build_multiple_testing.py`) |

Quick experiments go in `_dev/` (local only, not in git).
