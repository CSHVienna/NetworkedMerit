# R analysis scripts — *Networked merit: How networks and culture reshape academic hiring*

These scripts reproduce every survey-based result in the paper and SI. Run them from the
**repository root** (the folder that contains `code/`, `data/` and `results/`), e.g. by opening the
repo as an RStudio project, then `source("code/scripts_r/run_all.R")`.

| Script | Produces | Output |
|---|---|---|
| `00_setup.R` | packages, paths (all output folders), labels; sourced by every script | – |
| `01_prepare_data.R` | analysis data (local only), four country indices, α of the universalism index | `results/pre/predicted_probabilities/fig3_country_indices.csv`; local only: `data/work/{hiring_long,country_level}.rds` |
| `02_rq1_overall_effects.R` | RQ1: mixed-effects logit, AMEs (Fig. 2, SI Table A7) | `results/pre/ame/fig2.csv`, `results/pre/ame_mean_se/si_table_base_ames{,_model_summary}.csv`, `results/post/latex/average_marginal_effects/si_table_base_ames.tex` |
| `03_rq2_cultural_moderation.R` | RQ2: respondent-FE logits × cultural index (Fig. 3), BH-adjusted interaction tests, SI predicted-probability tables | `results/pre/predicted_probabilities/{fig3_values_all_panels,fig3_pvalues_all_panels,uni_v4,col_v5,power_v4,wvs_v5}.csv`, `results/pre/predicted_probabilities_mean_sd/si_table_*_predicted_probabilities.csv`, `results/post/latex/predicted_probabilities/si_table_*_predicted_probabilities.tex` |
| `04_country_indices_SI.R` | SI country tables, correlation tables, map inputs | `results/pre/cultural_indices/country_*.csv`, `results/pre/cultural_indices/correlations/si_correlations_*.csv`, `results/post/latex/country_indices/si_table_country_*_means.tex` |
| `05_descriptives_SI.R` | SI descriptive frequencies and birth-vs-residence mobility | `results/pre/respondents_summary/SI_counts_descriptives_N5883.csv`, `results/pre/respondents_summary/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv` |
| `06_sample_composition_table.R` | SI sample composition table (Table A5) | `results/pre/respondents_summary/sample_composition_{table,age_summary,country_full}.csv`, `results/post/latex/sample_composition/sample_composition_table.tex` |
| `07_robustness_without_US.R` | SI robustness check without US respondents | `results/pre/robustness/si_robustness_noUS_{ames,interactions}.csv`, `results/post/latex/robustness/si_table_robustness_noUS_*.tex`, `plots/robustness/si_robustness_noUS_*.pdf` |
| `run_all.R` | runs 01–07 in order | |

**Where the outputs go.** `results/pre/` holds what the Python pipeline (`code/scripts_py/`) reads to draw
the figures and SI tables. `results/post/latex/` and `plots/` hold the SI tables and figures that only these
R scripts make; `code/scripts_py/run_all.sh` does not rebuild them, so do not delete them unless you can rerun
these scripts (see [results/README.md](../../results/README.md)).

**Input data.** `data/country_level/` holds the public country-level indicators
(`country_indicators_paper.csv`), the Qualtrics country-code mapping (`qualtrics_country_codes.csv`) and
`codebook_countries.csv`. The raw Qualtrics export is **not shared** (participant privacy, GDPR, ethics
approval TUW Pilot REC 031_17032023_TUWREC); to re-run the pipeline, place it in `data/survey/responses/` as
`Perceptions of Network Fairness (final)_December 15, 2025_12.03.csv`. Script 01 writes respondent-level
intermediates to `data/work/`, which is git-ignored and must never be shared. 

Without the raw export these scripts cannot be rerun. The export is not public; researchers who want
access can contact Lisette Espín-Noboa (espin [at] csh.ac.at). All results computed from it are shared as aggregates in `results/pre/`
on Zenodo ([10.5281/zenodo.25560399](https://doi.org/10.5281/zenodo.25560399)), from which the Python
pipeline (`code/scripts_py/`) rebuilds its figures and tables. A few SI tables and figures are formatted
directly by these R scripts (country rankings, sample composition, robustness without US:
`results/post/latex/{country_indices,sample_composition,robustness}/`, `plots/robustness/`); their numbers
are in `results/pre/` too, and the files themselves are shared: the tables on Zenodo (`results/`), the figures in git (`plots/`).

**Samples.** Analytical sample: 5,883 respondents (50,522 evaluations) with at least one complete vignette
rating; RQ2 models use respondents whose country has a value on the index (universalism 5,516 / 123
countries; collectivism and power distance 5,305 / 66; traditionalism 5,455 / 94). Standard errors are
clustered by country (respondents without a country form one extra cluster). Interaction tests are
Benjamini–Hochberg adjusted across all 80 interaction terms (`q_value`, `significant_BH` in
`fig3_pvalues_all_panels.csv`).

**R packages.** DBI, duckdb, data.table, tidyverse, lme4, merDeriv, sandwich, margins, performance, fixest,
marginaleffects, broom, kableExtra, psych (rstudioapi optional).
