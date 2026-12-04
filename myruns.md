# Runs all-in-one

```bash
PYTHON=~/.conda/envs/py314PerceptionsNetworkFairness/bin/python FIG2_VERSION=7 FIG3_VERSION=25 bash code/scripts/run_all.sh
```

# Once, before everything (needs the email list)

```bash
### Gender, country and race counts of all invited authors -> results/pre/emails_summary/
python code/scripts/build_targeted_cache.py
```

# Runs one-by-one

## Figure 2
*AME results*

```bash
### Signal names only ("Broker advantage")
python code/scripts/plot_AME_overall.py --input results/pre/ame/fig2.csv --version 7 --out-dir plots/ame/ --ext pdf

### Signal names with their Figure 3 IDs ("R1: Broker advantage"); file name ends in _ids
python code/scripts/plot_AME_overall.py --input results/pre/ame/fig2.csv --version 7 --out-dir plots/ame/ --ext pdf --signal-ids
```

## Figure 3
*Prediction probabilities by culture*

```bash
### Paper figure: range box on the color bar (respondent mean +/- 1 SD) -> ..._v25_sdbox.pdf
python code/scripts/plot_AME_culture.py --values-file results/pre/predicted_probabilities/fig3_values_all_panels.csv --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --values-dir results/pre/predicted_probabilities_mean_sd/ --out-dir plots/predprob_culture/ --version 25 --ext pdf --sd-range-style box

### Paper figure with Benjamini-Hochberg significance (over all 80 tests) -> ..._v25_sdbox_bh.pdf
python code/scripts/plot_AME_culture.py --out-dir plots/predprob_culture/ --version 25 --ext pdf --sd-range-style box --bh

### Without the range -> ..._v25.pdf
python code/scripts/plot_AME_culture.py --out-dir plots/predprob_culture/ --version 25 --ext pdf

### Other range styles: strip (_sdstrip), brackets (_sdbrackets), shade (_sdrange)
python code/scripts/plot_AME_culture.py --out-dir plots/predprob_culture/ --version 25 --ext pdf --sd-range-style strip
```

### Summary

```bash
# respondent mean ± 1 SD, uncorrected p
python code/scripts/plot_AME_culture_summary.py --range sd --out-dir plots/predprob_culture/

# respondent mean ± 1 SD, BH-adjusted p
python code/scripts/plot_AME_culture_summary.py --range sd --bh --out-dir plots/predprob_culture/

# lowest → highest-scoring country, uncorrected p
python code/scripts/plot_AME_culture_summary.py --range full --out-dir plots/predprob_culture/

# lowest → highest-scoring country, BH-adjusted p
python code/scripts/plot_AME_culture_summary.py --range full --bh --out-dir plots/predprob_culture/
```

# Supplementary

```bash
### Worldmaps with barplots of cultural values
python code/scripts/plot_cultural_values.py --ncols 3 --width 730 --row-height 12 --ext pdf --out-dir plots/cultural_values/
```

```bash
### Distributions of respondents by survey question
python code/scripts/plot_survey_descriptives.py SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 --ext pdf --out-dir plots/descriptives/ --tables-dir results/post/descriptives/ --keep-unanswered --frequencies results/pre/respondents_summary/SI_counts_descriptives_N5883.csv
```

```bash
### Distributions of respondents by survey question: Mobility
python code/scripts/plot_survey_descriptives.py SD3_SD4 --ext pdf --out-dir plots/descriptives/ --tables-dir results/post/descriptives/ --keep-unanswered --mobility results/pre/respondents_summary/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv --mobility-top 25 --mobility-others --mobility-annotate "United States" Australia Canada Italy Germany India
```

## Multiple testing

```bash
### Figure 3 p-values, uncorrected and Benjamini-Hochberg-adjusted (grid of the 80 tests)
python code/scripts/plot_pvalues_bh.py --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/
```

## LaTeX tables

```bash
### Conjoint attributes (Table A1)
python code/scripts/build_attributes_table.py --out-dir results/post/latex/conjoint_attributes/
```

```bash
### Average marginal effects of the base model (Table A7)
python code/scripts/build_ame_table.py --ames-file results/pre/ame_mean_se/si_table_base_ames.csv --summary-file results/pre/ame_mean_se/si_table_base_ames_model_summary.csv --out-dir results/post/latex/average_marginal_effects/
```

```bash
### Predicted probabilities at the respondent mean -/+ 1 SD (one table per cultural dimension)
### Figure 3 layout only (in the SI) -> predicted_probabilities_compact_fig3_<dimension>.tex
python code/scripts/build_predprob_tables.py --values-dir results/pre/predicted_probabilities_mean_sd/ --country-file results/pre/predicted_probabilities/fig3_country_indices.csv --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out-dir results/post/latex/predicted_probabilities/

### Also the other layouts -> predicted_probabilities_compact_simple_<dimension>.tex, predicted_probabilities_og_<dimension>.tex
python code/scripts/build_predprob_tables.py --out-dir results/post/latex/predicted_probabilities/ --layouts compact_fig3 compact_simple og
```

# Optional

```bash
### Distributions of respondents by survey question: Mobility, back-to-back bars
python code/scripts/plot_survey_descriptives.py SD3_SD4 --ext pdf --out-dir plots/descriptives/ --tables-dir results/post/descriptives/ --keep-unanswered --mobility results/pre/respondents_summary/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv --mobility-top 25 --mobility-others --mobility-sideways
```

```bash
### Reported vs inferred demographics (SD1 gender, SD4 country, SD7 ethnicity; needs the non-public survey export)
### Also builds the name-match file the annotation tool below reads.
### Each question twice: with all matched respondents, and with --unique-candidates
### (only respondents whose name matches exactly one invited author; the numbers in the paper).
for q in SD1 SD4 SD7; do
  for unique in "" "--unique-candidates"; do
    python code/scripts/batch_compare_reported_vs_inferred_demographics.py -q $q --finished --top-coverage 1.0 $unique --out-dir plots/inference/ --tables-dir results/post/inference_validation/ --annotation data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv
  done
done
```

```bash
### Validation of the inferred demographics

### 1. FIRST (once, interactive): hand-check 100 random name matches; answers are saved after each key,
###    a rerun resumes. Already done (28 Oct 2026): email_metadata_name_match_annotation_size100.csv
python code/scripts/annotate_name_matches.py --match-file data/survey/respondents_metadata/email_metadata_name_match.parquet  --out-dir data/survey/respondents_metadata/ --seed 42 --size 100

### 2. THEN: validation tables and figures (reads the tables of the run above and the annotation)
python code/scripts/build_inference_validation.py --tables-dir results/post/inference_validation/ --out-dir plots/inference/ --annotation data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv
```

```bash
### Country indices: clusters, correlations, HTML report
python code/scripts/build_country_indices.py --out-dir results/post/country_indices/ --cache-file results/post/country_indices/country_indices.parquet
```
