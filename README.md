# PerceptionNetworkFairness
Perception of Network Fairness in Academic Hiring

## Setup

```bash
pip install -r requirements.txt   # Python 3.14
plotly_get_chrome                 # once: Chrome for kaleido (PDF export of the maps)
```

**Data** are not in this repository. Download them from Zenodo
(DOI: [10.5281/zenodo.XXXXXXX](https://doi.org/10.5281/zenodo.XXXXXXX), placeholder) and
unzip at the repository root (`unzip PerceptionNetworkFairness_data.zip -d .`). Survey
responses and the email list are not shared (privacy); the aggregated tables are.

## Folders

| Folder | Contents |
|---|---|
| `data/` | raw inputs: survey labels and exports, email list of invited authors, external country indices |
| `results/pre/` | **given to us** (model estimates, aggregated survey tables); only read |
| `results/post/` | **written by `run_all.sh`**; safe to delete and rebuild |
| `results/_provisional/` | stand-ins until the real files arrive (Table A7 inputs); not shared |
| `plots/` | figures of the paper and the SI; written by `run_all.sh`; in git |
| `code/libs/` | all logic ([README](code/libs/README.md)) |
| `code/scripts/` | one command-line script per output ([README](code/scripts/README.md): every step and its parameters) |
| `code/notebooks/` | read-only: the numbers quoted in the paper ([README](code/notebooks/README.md)) |
| `tests/` | `pytest tests` (~30 s); `pytest tests --regression` reruns every script on the real data (~6 min) |

Every folder in `data/` and `results/` has a README saying what is there and where it
comes from. `data/` and `results/` are not in git (they are on Zenodo); `plots/` is.

## Pipeline

**1. Country indices.** External country indices (`data/external/country_indices/`),
harmonized to ISO codes, correlated and clustered.
`build_country_indices.py` → `results/post/country_indices/`.

**2. Models** (R, outside this repository). Mixed logit and fixed-effects
models of the conjoint choices → `results/pre/`: average marginal effects (Fig. 2),
predicted probabilities by cultural dimension (Fig. 3, SI tables), the cultural
indices per country and the aggregated survey counts.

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

**4. Figures and tables.** One command rebuilds everything this repository makes
(steps 1, 3.2–3.5 and all figures and LaTeX tables):
```bash
FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts/run_all.sh            # → plots/, results/post/
FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts/run_all.sh tmp/rerun  # → tmp/rerun/ instead
```
`FIG2_VERSION` / `FIG3_VERSION` (required) only name the files of Fig. 2 and Fig. 3
(`ame_plot_overall_v<N>[_ids].pdf`, `pred_supergroups_RQ2-5_v<N>[_sd<style>].pdf`); pass a new
one to keep the previous figure. It reads `data/`, `results/pre/`, `results/_provisional/`
and writes only `plots/` and `results/post/`. Run step 3.1 once before. Each step and
its parameters: [code/scripts/README.md](code/scripts/README.md).

## Notes

* Cultural indices are z-scores across countries: 0 is the average **country**, in Fig. 3
  and the SI maps alike. "Mean ± 1 SD" (Results, SI tables) is across **respondents**.
* Table A7 is built from `results/_provisional/`, typed in from the table itself until
  the model export arrives.
* The data-collection scripts (`batch_qualtrics_*`, `batch_openalex_*`,
  `batch_features_generator.py`) need API access and `config.conf` at the root:
  ```ini
  [qualtrics]
  config_path = /path/to/qualtrics/config/file/with/apikey/and/datacenter
  survey_name = <name_of_the_survey>
  file_upload_tag = QID<QUESTION_ID>_FILE_ID
  ```
