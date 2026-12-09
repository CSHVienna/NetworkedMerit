# R analysis scripts — *Networked merit: How networks and culture reshape academic hiring*

These scripts reproduce every survey-based result in the paper and SI. Run them from the
**repository root** (the folder that contains `code/`, `data/` and `results/`), e.g. by opening the
repo as an RStudio project, then `source("code/scripts/run_all.R")`.

| Script | Produces | Output (in `results/`) |
|---|---|---|
| `00_setup.R` | packages, paths, labels (sourced by every script) | – |
| `01_prepare_data.R` | analysis data (local only), four country indices, α of the universalism index | `plot_data/fig3_country_indices.csv` |
| `02_rq1_overall_effects.R` | RQ1: mixed-effects logit, AMEs (Fig. 2, SI AME table) | `tables/fig2.csv`, `tables/si_table_base_ames.*`, `figures/hiring_base.pdf` |
| `03_rq2_cultural_moderation.R` | RQ2: respondent-FE logits × cultural index (Fig. 3), BH-adjusted interaction tests, SI predicted-probability tables | `plot_data/fig3_values_all_panels.csv`, `plot_data/fig3_pvalues_all_panels.csv`, `plot_data/{uni_v4,col_v5,power_v4,wvs_v5}.csv`, `tables/si_table_*_predicted_probabilities.*` |
| `04_country_indices_SI.R` | SI country tables, correlation tables, map inputs | `tables/si_table_country_*_means.tex`, `tables/si_correlations_*.csv`, `country_indices_for_maps/*.csv` |
| `05_descriptives_SI.R` | SI descriptive frequencies and birth-vs-residence mobility | `tables/SI_counts_descriptives_N5883.csv`, `tables/SI_mobility_birth_vs_residence_N5883.csv` |
| `06_sample_composition_table.R` | SI sample composition table | `tables/sample_composition_*` |
| `07_robustness_without_US.R` | SI robustness check without US respondents | `tables/si_robustness_noUS_*`, `tables/si_table_robustness_noUS_*.tex`, `figures/si_robustness_noUS_*.pdf` |
| `run_all.R` | runs 01–07 in order | |

**Input data.** `data/country_level/` holds the public country-level indicators
(`country_indicators_paper.csv`), the Qualtrics country-code mapping (`qualtrics_country_codes.csv`) and
`codebook_countries.csv`. The raw Qualtrics export is **not shared** (participant privacy, GDPR, ethics
approval TUW Pilot REC 031_17032023_TUWREC); to re-run the pipeline, place it in `data/raw/` as
`Perceptions of Network Fairness (final)_December 15, 2025_12.03.csv`. Script 01 writes respondent-level
intermediates to `data/work/`, which is git-ignored and must never be shared. Without the raw export, all
figures and tables can be redrawn from the aggregate files in `results/`.

**Samples.** Analytical sample: 5,883 respondents (50,522 evaluations) with at least one complete vignette
rating; RQ2 models use respondents whose country has a value on the index (universalism 5,516 / 123
countries; collectivism and power distance 5,305 / 66; traditionalism 5,455 / 94). Standard errors are
clustered by country (respondents without a country form one extra cluster). Interaction tests are
Benjamini–Hochberg adjusted across all 80 interaction terms (`q_value`, `significant_BH` in
`fig3_pvalues_all_panels.csv`).

**R packages.** DBI, duckdb, data.table, tidyverse, lme4, merDeriv, sandwich, margins, performance, fixest,
marginaleffects, broom, kableExtra, psych (rstudioapi optional).
