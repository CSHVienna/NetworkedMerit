# Runs all-in-one

```python 
FIG2_VERSION=6 FIG3_VERSION=24 bash code/scripts/run_all.sh
```

# Runs one-by-one

## Figure 2
*AME results*

```python
python code/scripts/plot_AME_overall.py --input results/pre/ame/fig2.csv --version 5 --out-dir plots/ame/ --ext pdf
```

## Figure 3
*Prediction probabilities by culture*

```python
### Regular figure
python code/scripts/plot_AME_culture.py --values-file results/pre/predicted_probabilities/fig3_values_all_panels.csv --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 23 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf
```

```python
### Figure with range box on the color bar (mean +/- SD)
python code/scripts/plot_AME_culture.py --values-file results/pre/predicted_probabilities/fig3_values_all_panels.csv --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 23 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf --show-sd-range --sd-range-style box
```

```python
### Figure with range brackets on the color bar (mean +/- SD)
python code/scripts/plot_AME_culture.py --values-file results/pre/predicted_probabilities/fig3_values_all_panels.csv --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 23 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf --show-sd-range --sd-range-style strip
```

```python
### Figure with range brackets over the whole subplot (mean +/- SD)
python code/scripts/plot_AME_culture.py --values-file results/pre/predicted_probabilities/fig3_values_all_panels.csv --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 23 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf --show-sd-range --sd-range-style brackets
```

```python
### Figure with shaded range (mean +/- SD)
python code/scripts/plot_AME_culture.py --values-file results/pre/predicted_probabilities/fig3_values_all_panels.csv --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 23 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf --show-sd-range --sd-range-style shade
```

# Supplementary

```python
### Worldmaps with barplots of cultural values
python code/scripts/plot_cultural_values.py --ncols 3 --width 730 --row-height 12 --ext pdf --out-dir plots/cultural_values/
```

```python
### Distributions of respondents by survey question
python code/scripts/plot_survey_descriptives.py SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 --ext pdf --out-dir plots/descriptives/ --keep-unanswered --frequencies results/pre/respondents_summary/SI_counts_descriptives_N5883.csv 
```

```python
### Distributions of respondents by survey question: Mobility
python code/scripts/plot_survey_descriptives.py SD3_SD4 --ext pdf --out-dir plots/descriptives/ --keep-unanswered --mobility results/pre/respondents_summary/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv --mobility-top 25 --mobility-others --mobility-annotate "United States" Australia Canada Italy Germany India
```

## LaTeX tables

```python
### Conjoint attributes (Table A1)
python code/scripts/build_attributes_table.py --out-dir results/post/latex/conjoint_attributes/
```

```python
### Average marginal effects of the base model (Table A7; inputs still provisional)
python code/scripts/build_ame_table.py --ames-file results/_provisional/base_ames.csv --summary-file results/_provisional/base_model_summary.csv --out-dir results/post/latex/average_marginal_effects/
```

```python
### Predicted probabilities at the respondent mean -/+ 1 SD (one table per cultural dimension)
python code/scripts/build_predprob_tables.py --values-dir results/pre/predicted_probabilities_mean_sd/ --country-file results/pre/predicted_probabilities/fig3_country_indices.csv --out-dir results/post/latex/predicted_probabilities/
```

# Optional

```python
### Benjamini-Hochberg correction of the Figure 3 p-values (table and figure)
python code/scripts/build_multiple_testing.py --pvalues-file results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv --out results/post/multiple_testing/fig3_pvalues_all_panels_bh.csv --plots-dir plots/predprob_culture/
```

```python
### Distributions of respondents by survey question: Mobility, back-to-back bars
python code/scripts/plot_survey_descriptives.py SD3_SD4 --ext pdf --out-dir plots/descriptives/ --keep-unanswered --mobility results/pre/respondents_summary/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv --mobility-top 25 --mobility-others --mobility-sideways
```

```python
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

```python
### Validation of the inferred demographics

### 1. FIRST (once, interactive): hand-check 100 random name matches; answers are saved after each key,
###    a rerun resumes. Already done (28 Oct 2026): email_metadata_name_match_annotation_size100.csv
python code/scripts/annotate_name_matches.py --match-file data/survey/respondents_metadata/email_metadata_name_match.parquet  --out-dir data/survey/respondents_metadata/ --seed 42 --size 100

### 2. THEN: validation tables and figures (reads the tables of the run above and the annotation)
python code/scripts/build_inference_validation.py --tables-dir results/post/inference_validation/ --out-dir plots/inference/ --annotation data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv
```

```python
### Country indices: clusters, correlations, HTML report
python code/scripts/build_country_indices.py --out-dir results/post/country_indices/ --cache-file results/post/country_indices/country_indices.parquet
```
