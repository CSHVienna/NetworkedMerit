# Runs

## Figure 2
*AME results*

```python
python code/scripts/plot_AME_overall.py --input results/effects/fig2.csv --version 3 --out-dir plots/ame/ --ext pdf
```

## Figure 3
*Prediction probabilities by culture*

```python
### Regular figure
python code/scripts/plot_AME_culture.py --values-file results/effects/fig3_values_all_panels.csv --pvalues-file results/effects/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 20 --font-scale 1.3 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf
```

```python
### Figure with shaded range (mean +/- SD)
python code/scripts/plot_AME_culture.py --values-file results/effects/fig3_values_all_panels.csv --pvalues-file results/effects/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 21 --font-scale 1.3 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf --show-sd-range --sd-range-style brackets
```

```python
### Figure with range brackets (mean +/- SD)
python code/scripts/plot_AME_culture.py --values-file results/effects/fig3_values_all_panels.csv --pvalues-file results/effects/fig3_pvalues_all_panels.csv --out-dir plots/predprob_culture/ --version 21 --font-scale 1.3 --bipolar --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors --ext pdf --show-sd-range --sd-range-style brackets
```

# Supplementary

```python
### Worldmaps with barplots of cultural values
python code/scripts/plot_cultural_values.py --ncols 3 --width 730 --row-height 12 --ext pdf --out-dir plots/cultural_values/
```

```python
### Distributions of respondents by survey question
python code/scripts/plot_survey_descriptives.py SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 --ext pdf --out-dir plots/descriptives/ --keep-unanswered --frequencies results/tables/respondents_metadata_aggregated/SI_counts_descriptives_N5883.csv 
```

```python
### Distributions of respondents by survey question: Mobility
python code/scripts/plot_survey_descriptives.py SD3_SD4 --ext pdf --out-dir plots/descriptives/ --keep-unanswered --mobility results/tables/respondents_metadata_aggregated/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv --mobility-top 25 --mobility-others --mobility-annotate "United States" Australia Canada Italy Germany India
```

# Annotation
*Tool to manually label demographics to random sampled respondents*

``` python
python code/scripts/annotate_name_matches.py --match-file data/survey/respondents_metadata/email_metadata_name_match.parquet  --out-dir data/survey/respondents_metadata/ --show-demographics --seed 42 --size 100
```
