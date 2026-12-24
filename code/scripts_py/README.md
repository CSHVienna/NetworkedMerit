# Scripts (`code/scripts_py/`)

One command-line script per output; the logic is in `code/libs/`. Every script runs
from any directory, and `--help` lists its parameters. Defaults (`code/libs/utils/paths.py`):
inputs from `data/`, `results/pre/`; outputs to `results/post/`
and `plots/`. `run_all.sh` runs everything below except the steps marked *once*, with
the settings of the paper.

## 1. Country indices

| Script | Main parameters | Reads → writes |
|---|---|---|
| `build_country_indices.py` | `--n-clusters 5 --seed 42 --cache-file …` | `data/external/country_indices/` → `results/post/country_indices/` (tables, `plots/`, HTML report) |

## 2. Models

R scripts in `code/scripts_r/` ([README](../scripts_r/README_R.md)); their outputs are in `results/pre/`.

## 3. Respondents vs invited authors

| Step | Script | Main parameters | Reads → writes |
|---|---|---|---|
| 3.1 *once* | `build_targeted_cache.py` | | email list (`data/survey/target/`) → `results/pre/emails_summary/targeted_distributions_cache.csv` |
| 3.2 | `batch_compare_reported_vs_inferred_demographics.py` | `-q SD1\|SD4\|SD7 --finished --top-coverage 1.0`, each with and without `--unique-candidates` ¹ | survey export, email list → name-match file (`data/survey/respondents_metadata/`), `plots/inference/`, `results/post/inference_validation/` |
| 3.3 *once* | `annotate_name_matches.py` | `--seed 42 --size 100`; keys `c`/`i`/`u`, `d` shows demographics | name-match file → `…_annotation_size100.csv` (same folder; not shared) |
| 3.4 | `build_inference_validation.py` | `--annotation …_annotation_size100.csv` | 3.2 tables + 3.3 → `validation_*` in `plots/inference/`, `results/post/inference_validation/` |
| 3.5 | `plot_survey_descriptives.py` | `SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 --keep-unanswered`; `SD3_SD4 --mobility-top 25 --mobility-others` (vertical, and `--mobility-sideways`) | `results/pre/respondents_summary/`, 3.1 → `plots/descriptives/`, `results/post/descriptives/` |

¹ Respondents are linked by full name. `--unique-candidates` keeps only names that match
exactly one invited author (the numbers in the paper); without it, homonyms are included.

## 4. Figures and tables

| Output | Script | Main parameters | Reads → writes |
|---|---|---|---|
| Fig. 2 | `plot_AME_overall.py` | `--version $FIG2_VERSION`; without and with `--signal-ids` ("R1: Broker advantage", file name `_ids`) | `results/pre/ame/` → `plots/ame/` |
| Fig. 3 | `plot_AME_culture.py` | `--version $FIG3_VERSION --sd-range-style box` (the paper figure, with the ± 1 SD box); `--sd-range-style strip\|brackets\|shade` for the other range styles, no `--sd-range-style` without it, `--bh` for Benjamini-Hochberg significance (file name `_bh`) ² | `results/pre/predicted_probabilities/`, `results/pre/predicted_probabilities_mean_sd/` (± 1 SD) → `plots/predprob_culture/` |
| SI, summary of Fig. 3 | `plot_AME_culture_summary.py` | `--range sd\|full`, with and without `--bh` (four runs) | `results/pre/predicted_probabilities/`, `results/pre/predicted_probabilities_mean_sd/` → `plots/predprob_culture/fig3_moderation_summary_<range>[_bh].pdf` |
| SI, p-values of Fig. 3 before and after BH | `plot_pvalues_bh.py` | | `fig3_pvalues_all_panels.csv` → `plots/predprob_culture/fig3_pvalues_bh.pdf` |
| SI, cultural values per country | `plot_cultural_values.py` | | `results/pre/cultural_indices/` → `plots/cultural_values/` |
| SI Table A1, conjoint attributes | `build_attributes_table.py` | | (defined in `code/libs/effects/attributes_table.py`) → `results/post/latex/conjoint_attributes/` |
| SI Table A7, base model | `build_ame_table.py` | | `results/pre/ame_mean_se/` → `results/post/latex/average_marginal_effects/` |
| SI tables, predicted probabilities | `build_predprob_tables.py` | `--layouts compact_fig3` (default, in the SI; also `compact_simple`, `og`) → `predicted_probabilities_<layout>_<dimension>.tex` | `results/pre/predicted_probabilities_mean_sd/` → `results/post/latex/predicted_probabilities/` |

² The respondent mean ± 1 SD (the Low / Mean / High of the SI tables, read from
`results/pre/predicted_probabilities_mean_sd/`) as a box (`_sdbox`, in the paper, the
default style) or brackets (`_sdstrip`) on the color bar, brackets over the subplot
(`_sdbrackets`) or a shaded band (`_sdrange`).

All figure scripts take `--out-dir` and `--ext`; table folders are `--tables-dir`; the
significance threshold `--alpha` defaults to `ALPHA` (0.05) in `libs/utils/constants.py`.

## Other

* `run_all.sh`: all of the above (see the top-level README).
* `build_survey_country_codes.py`: Qualtrics country answers → ISO codes
  (`data/survey/labels/qualtrics_country_codes.csv`); rerun when the survey labels change.
* Data collection (API access, `config.conf`): `batch_qualtrics_codes.py`,
  `batch_qualtrics_downloader.py`, `batch_openalex_data_extraction.py`,
  `batch_features_generator.py` (the last three log to `logs/`).
