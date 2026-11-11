# Notebooks (`code/notebooks/`)

Read-only: they load results with `code/libs/`, display them and print the
numbers quoted in the paper. They write no files; the figures and tables are
saved by the scripts in `code/scripts/` (see the top-level README).

| Notebook | Content |
|---|---|
| `1_country_indices` | Exploration of the country indices, clusters and correlations (`build_country_indices.py`) |
| `2_country_indices_maps` | Coverage of the cultural values in the analytical sample (SI table) |
| `3_descriptives` | Sample descriptives quoted in the paper |
| `4_inference_validation` | Validation of the inferred demographics, with the paper's paragraph |
| `5_multiple_testing` | Benjamini–Hochberg correction of Figure 3 (`build_multiple_testing.py`) |
| `6_predprob_tables` | Preview of the SI predicted-probability tables (`build_predprob_tables.py`) |

Quick experiments go in `_dev/` (local only, not in git).
