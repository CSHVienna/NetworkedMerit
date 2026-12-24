# NetworkedMerit
Perception of Network Fairness in Academic Hiring

## Setup

```bash
pip install -r requirements.txt   # Python 3.14
plotly_get_chrome                 # once: Chrome for kaleido (PDF export of the maps)
```

The R models (`code/scripts_r/`) need R with the packages listed in
[code/scripts_r/README_R.md](code/scripts_r/README_R.md).

## Data

`data/` and `results/` are not in this repository. They are archived on Zenodo:
[10.5281/zenodo.25560399](https://zenodo.org/records/25560399?preview=1&token=eyJhbGciOiJIUzUxMiIsImlhdCI6MTc5ODEyMzcwOSwiZXhwIjoxODMwMjExMTk5fQ.eyJpZCI6Ijc3OTVmM2JlLWEwNTUtNGU1MS1hYzdhLTYyZWFiNjJlM2MwZCIsImRhdGEiOnt9LCJyYW5kb20iOiIzNWY1NDg2M2U3MjMzZDUzMGMyOWE2MWM1YjVmMjY1MyJ9.1M-4cwNGBqd5rGPjTEh3uSfLt1pQAGl0NLrjSbiEy4IwExIZPGNr16Wg7-b9_42gGBGKivEtyNpRtHjwHIfydw).
Download them and untar them at the repository root:
```
tar -xzf data-public.tar.gz
tar -xzf results-public.tar.gz
```
so that `data/` and `results/` sit next to `code/`. Survey responses and the email list of
invited authors are not shared (participant privacy); the aggregated tables are.

## Folders

| Folder | Contents |
|---|---|
| `data/` | raw inputs: survey labels, country-level indicators of the R models (`country_level/`), external country indices ([README](data/README.md)); on Zenodo |
| `results/pre/` | inputs of the Python pipeline: model estimates (from `code/scripts_r/`), aggregated survey tables, robustness check; only read ([README](results/README.md)); on Zenodo |
| `results/post/` | **written by `run_all.sh`**, except `latex/robustness/` (by `code/scripts_r/07_robustness_without_US.R`; not rebuilt by `run_all.sh`, see [results/README.md](results/README.md)); on Zenodo |
| `plots/` | figures of the paper and the SI; written by `run_all.sh`, except `robustness/` (by `code/scripts_r/07_robustness_without_US.R`); in git |
| `code/libs/` | all Python logic ([README](code/libs/README.md)) |
| `code/scripts_py/` | one Python command-line script per output, and `run_all.sh` ([README](code/scripts_py/README.md): every step and its parameters) |
| `code/scripts_r/` | the R models of the conjoint choices, robustness check and SI aggregates ([README](code/scripts_r/README_R.md)) |
| `code/notebooks/` | read-only: the numbers quoted in the paper ([README](code/notebooks/README.md)) |
| `tests/` | `pytest tests` (~30 s); `pytest tests --regression` reruns every script on the real data (~6 min) |

Every folder in `data/` and `results/` has a README saying what is there and where it
comes from.

## Pipeline

**1. Country indices.** External country indices (`data/external/country_indices/`),
harmonized to ISO codes, correlated and clustered.
`build_country_indices.py` → `results/post/country_indices/`.

**2. Models** (R, `code/scripts_r/`, needs the non-public survey export). Run from the
repository root: `Rscript code/scripts_r/run_all.R`. Mixed logit (RQ1) and
respondent-fixed-effects (RQ2) models of the conjoint choices, with the country-level
indicators of `data/country_level/` → `results/pre/`: average marginal effects
(Fig. 2, SI Table A7), predicted probabilities by cultural dimension (Fig. 3, SI tables),
the cultural indices per country, the aggregated survey counts and sample composition,
and the robustness check without US respondents (`results/pre/robustness/`,
`results/post/latex/robustness/`, `plots/robustness/`). Each script and its outputs:
[code/scripts_r/README_R.md](code/scripts_r/README_R.md).

**3. Respondents vs invited authors** (SI; needs the non-public survey export and email list):
1. `build_targeted_cache.py`: gender, country and race counts over all invited authors
   → `results/pre/emails_summary/` (once).
2. `batch_compare_reported_vs_inferred_demographics.py`: links respondents to invited
   authors by full name and compares self-reported with inferred demographics.
3. `annotate_name_matches.py`: hand-check 100 random name matches (once, interactive;
   done 28 Oct 2026).
4. `build_inference_validation.py`: accuracy of the matches and the inferred demographics.
5. `plot_survey_descriptives.py`: respondents vs invited authors (SD1, SD4, SD7) and the
   other survey descriptives.

**4. Figures and tables.** One command rebuilds every figure and LaTeX table the Python
pipeline makes (steps 1, 3.2–3.5 and all figures and tables except those of the R models):
```bash
FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts_py/run_all.sh            # → plots/, results/post/
FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts_py/run_all.sh tmp/rerun  # → tmp/rerun/ instead
```
`FIG2_VERSION` / `FIG3_VERSION` (required) only name the files of Fig. 2 and Fig. 3
(`ame_plot_overall_v<N>[_ids].pdf`, `pred_supergroups_RQ2-5_v<N>[_sd<style>].pdf`); pass a new
one to keep the previous figure. It reads `data/` and `results/pre/`
and writes only `plots/` and `results/post/`. Run step 3.1 once before. Each step and
its parameters: [code/scripts_py/README.md](code/scripts_py/README.md).

Without the non-public survey export, steps 2, 3.1 and 3.2 cannot be rerun; everything
else is rebuilt from the files on Zenodo.

## Notes

* Cultural indices are z-scores across countries: 0 is the average **country**, in Fig. 3
  and the SI maps alike. "Mean ± 1 SD" (Results, SI tables) is across **respondents**.
* The data-collection scripts (`batch_qualtrics_*`, `batch_openalex_*`,
  `batch_features_generator.py`) need API access and `config.conf` at the root:
  ```ini
  [qualtrics]
  config_path = /path/to/qualtrics/config/file/with/apikey/and/datacenter
  survey_name = <name_of_the_survey>
  file_upload_tag = QID<QUESTION_ID>_FILE_ID
  ```
