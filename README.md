# PerceptionNetworkFairness
Perception of Network Fairness in Academic Hiring

## Data

The data are not in this repository. Download them from Zenodo
(DOI: [10.5281/zenodo.XXXXXXX](https://doi.org/10.5281/zenodo.XXXXXXX) — placeholder
until the record is published) and unzip the archive at the repository root:
```bash
unzip PerceptionNetworkFairness_data.zip -d .
```
The archive has the same folder layout as the repository, so every file lands where
the scripts expect it (`data/…`, `results/…`), including the README in each
subfolder saying what goes there and how it was obtained. Git keeps only
`data/README.md`, `results/README.md`, and the figures in `plots/`. Survey responses and respondent metadata are not shared, to protect the
respondents' privacy; the figures only need the aggregated tables, which are on
Zenodo.

## Reproducing the paper figures

Every figure comes from one script in `code/scripts/`. Scripts resolve their
paths from their own location, so they run from any directory; the commands
below are written from the repository root and are the ones used for the paper,
in this order.

| Step | Figure | Script | Inputs | Output in `plots/` |
|---|---|---|---|---|
| 1 | Fig. 2, overall AMEs | `plot_AME_overall.py` | `results/effects/fig2.csv` | `ame/` |
| 2 | Fig. 3, predicted probabilities | `plot_AME_culture.py` | `results/effects/fig3_{values,pvalues}_all_panels.csv` | `predprob_culture/` |
| 3 | SI, cultural values per country | `plot_cultural_values.py` | `results/cultural_indices/country_<dim>.csv` | `cultural_values/` |
| 4 | SI, survey descriptives | `plot_survey_descriptives.py` | `SI_counts_descriptives_N5883.csv`¹, `targeted_distributions_cache.csv`² | `descriptives/SA/`, `descriptives/SD/` |
| 5 | SI, birth vs residence country | `plot_survey_descriptives.py` | `SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv`¹ | `descriptives/SD/` |

¹ In `results/tables/respondents_metadata_aggregated/`. ² In `results/tables/emails_summary/`.
Each `results/tables/` folder has a README on where its files come from.

The input tables (`results/effects/fig2.csv`, `fig3_*.csv`,
`results/cultural_indices/country_*.csv` and the SI tables) are produced
by the model estimation and sample preparation outside this repository.

### 1. Figure 2: overall average marginal effects
```bash
python code/scripts/plot_AME_overall.py --input results/effects/fig2.csv --version 2 --out-dir plots/ame/ --ext pdf
```
Writes `plots/ame/ame_plot_overall_v2.pdf` (no `_v<N>` without
`--version`; `--ext pdf png` adds a titled PNG) (paper: `images/ame_plot_overall.pdf`).

### 2. Figure 3: predicted probabilities by cultural dimension
```bash
python code/scripts/plot_AME_culture.py \
    --values-file results/effects/fig3_values_all_panels.csv \
    --pvalues-file results/effects/fig3_pvalues_all_panels.csv \
    --out-dir plots/predprob_culture/ --version 19 \
    --font-scale 1.3 --bipolar --values-to-show all --nonsignificant-alpha 0.1 \
    --show-random --show-culture-colors --ext pdf
```
Lines and confidence bands come from `results/effects/fig3_values_all_panels.csv`
(`estimate`, `conf.low`, `conf.high`). A contrast is drawn opaque when its p-value in
`results/effects/fig3_pvalues_all_panels.csv` is below `--alpha` (default 0.05) and
faded to `--nonsignificant-alpha` otherwise. Writes
`plots/predprob_culture/pred_supergroups_RQ2-5_v19.pdf`
(paper: `images/pred_supergroups_RQ2-5_v<N>.pdf`). `--values-to-show positive`
draws only the "signal present" contrasts.

### 3. SI: cultural values per country (map + ranked bars)
```bash
python code/scripts/plot_cultural_values.py --ncols 3 --width 730 --row-height 12 --ext pdf --out-dir plots/cultural_values/
```
One figure per dimension (universalism, collectivism, power distance,
traditionalism) from the model z-scores in `results/cultural_indices/country_<dim>.csv`,
written to `plots/cultural_values/map-bars_<dim>_3col.pdf`. This is the
"Figures 7–10" cell of `code/notebooks/2_country_indices_maps.ipynb`; the
notebook also has the exploratory variants (plain maps, 2x2 grid, ranked bars,
heatmap). PDF export needs `kaleido`. Positional names plot only some
dimensions, and `--ext html` gives an interactive figure, e.g.
`python code/scripts/plot_cultural_values.py universalism --ext html`.

### 4. SI: survey descriptives
```bash
python code/scripts/plot_survey_descriptives.py SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 \
    --ext pdf --out-dir plots/descriptives/ --keep-unanswered \
    --frequencies results/tables/respondents_metadata_aggregated/SI_counts_descriptives_N5883.csv
```
Reads the aggregated answer counts of the analytical sample and writes
`plots/descriptives/<SA|SD>/<id>_<name>_<kind>.<ext>`, plus the plotted shares
as `results/tables/descriptives/<id>_<name>_<kind>_distribution.csv` (another folder
with `--table-dir`, none with `--no-csv`):

| Question | Figure | File suffix |
|---|---|---|
| SA1 success factors in hiring | 100% stacked bars, one per factor | `_hbar` |
| SA3 network impact on career, SD2 birth year, SD3 country of birth, SD8 financial situation | bars per answer | `_vbar` |
| SD1 gender, SD4 country of residence, SD7 ethnicity | respondents vs targeted authors | `_respondents_vs_targeted` |

`--keep-unanswered` includes respondents with no recorded answer in the shares.
Questions missing from the SI table are skipped with a message; countries use
short names (`libs.country.short_name`). Without question IDs the script plots
all questions (`python code/scripts/plot_survey_descriptives.py --ext pdf png`).

The targeted-author counts (SD1, SD4, SD7) are read from
`results/tables/emails_summary/targeted_distributions_cache.csv` (another path with
`--targeted-cache`). To compute them the first time, or recompute them when the
email metadata changes, add `--build-targeted-cache` to the command above: it
streams `data/survey/target/emails_corresponding_authors_metadata_nonpublic.csv.tar.gz`
(all targeted corresponding authors), rewrites the cache, then plots as usual.

The question list and plot settings are in `QUESTIONS` at the top of the script; the data and plotting helpers are in
`code/libs/survey/descriptives.py` and `code/libs/visuals/survey.py`.

### 5. SI: country of birth vs country of residence (mobility)
Two versions of the same figure, from the per-country mobility table. Vertical bars,
with the net of selected countries written next to their marker:
```bash
python code/scripts/plot_survey_descriptives.py SD3_SD4 --ext pdf --out-dir plots/descriptives/ \
    --keep-unanswered \
    --mobility results/tables/respondents_metadata_aggregated/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv \
    --mobility-top 25 --mobility-others \
    --mobility-annotate "United States" Australia Canada Italy Germany India
```
Back-to-back horizontal bars (`--mobility-sideways`), with the net of every country
in a column on the right (`--mobility-annotate` has no effect here):
```bash
python code/scripts/plot_survey_descriptives.py SD3_SD4 --ext pdf --out-dir plots/descriptives/ \
    --keep-unanswered \
    --mobility results/tables/respondents_metadata_aggregated/SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv \
    --mobility-top 25 --mobility-others --mobility-sideways
```
Per country: respondents who left their country of birth vs those who arrived from
abroad, for the 25 countries with most movers and the rest summed into "Others".
Writes `plots/descriptives/SD/SD3_SD4_mobility_vbar.pdf` and
`SD3_SD4_mobility_butterfly.pdf`, with the full country tables
`results/tables/descriptives/SD3_SD4_mobility_{vbar,butterfly}_table.csv`.

### Additional commands
Not part of the run above: A is needed only when the survey's country labels
change, B is a check of the inferred demographics.

#### A. Survey country answers → ISO codes
```bash
python code/scripts/build_survey_country_codes.py
```
Writes `data/survey/labels/qualtrics_country_codes.csv`, the mapping from every
Qualtrics country answer (SD3 country of birth, SD4 country of residence; both use
one list) to `country_code` (ISO 3-letter), `country_name` and `country_short`.
Join survey data to the country files in `results/countries/` on `country_code`:
the names differ ("United States of America" in the survey, "United States" in the
indices). The script stops if a country option cannot be resolved; add an alias in
`code/libs/country/normalize.py` and run it again. Re-run it if the survey's labels
in `data/survey/labels/` change.

#### B. Reported vs inferred demographics
Checks how well the demographics inferred for the targeted authors match what
respondents reported in the survey:

| Survey (self-reported) | Email metadata (inferred for the invited authors) |
|---|---|
| SD1 gender | `inferred_gender` (predicted from the name) |
| SD4 country of residence | `country` (country of affiliation) |
| SD7 ethnicity | `inferred_race` (predicted from the name) |

Two scripts, run from the repository root (unlike the plotting scripts, their
paths are relative). Both take the raw response export as downloaded from
Qualtrics as first argument: the `.zip` holding one CSV (or that CSV itself), with
question IDs as column names and the question texts in the second row.

**How responses are linked.** The survey has no email or recipient field, so the
only link is the name. The full name each respondent typed in the survey (ND1,
"Full name (first name, last name)") is normalized (accents removed, lowercase,
letters only) and must equal the normalized `fullname` of an invited author in
`data/survey/target/emails_corresponding_authors_metadata_nonpublic.csv.tar.gz`.
This is an exact match, not fuzzy matching. A name can match several invited
authors (homonyms, or one author with several email addresses); these are kept as
numbered candidates. No other respondent data are used: the ORCID and Google
Scholar lookups in `data/survey/respondents_metadata/respondent_orcid_scholar_data_v3*.csv`
often returned the wrong profile.

The match is saved in `data/survey/respondents_metadata/email_metadata_name_match.parquet`
(another folder with `--match-dir`), one row per (response, candidate), for the
analysed responses only: those passing the filters below. Columns say where each
value comes from: `survey_*` was typed by the respondent (name, institution AC7,
the ORCID/Scholar/ResearchGate/Web of Science/Scopus links they gave, SD1/SD4/SD7
answers), `em_*` comes from the email metadata (`em_email`, `em_fullname`,
`em_country`, `em_organizations`, `em_topics`, `em_inferred_gender`, …); `filters`
and `survey_export` record how it was made.

**1. Build the match file** by running the comparison once (step 3), for example
for SD1 without `--annotation`. The first run scans the email metadata in about
2–3 minutes. The file is rebuilt automatically when the survey export or the
filters change, or with `--rebuild-match`.

**2. Check the matches by hand.**
```bash
python code/scripts/annotate_name_matches.py --seed 42 --size 100
```
Reads only the match file: draws 100 random responses from it and shows them one
at a time: what the respondent typed in the survey (name, institution AC7, the
ORCID/Scholar/ResearchGate/Web of Science/Scopus links they gave) next to each
email-metadata candidate (name, email, affiliation country, organizations,
topics). For each you answer whether it is the same person: `c` correct, `i`
incorrect, `u` unsure (`n` adds a note, `s` skips, `b` goes back, `q` quits).
When there are several candidates and you answer `c`, it asks which one(s).
Demographics (SD1/SD4/SD7 answers and inferred values) are hidden, since judging
by them would be circular; `d` reveals them for one response, and every label
records whether they were seen (`saw_demographics`). Answers are saved after
each key to `data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv`
(not shared: it holds names and emails);
running the same command again resumes. `--summary-only` prints progress and the
share of correct matches (all labels and blind labels, with a 95% interval).

**3. Compare reported and inferred demographics.** One question per run:
```bash
for q in SD1 SD4 SD7; do
  python code/scripts/batch_compare_reported_vs_inferred_demographics.py \
      "data/survey/responses/Perceptions+of+Network+Fairness+(final)_September+9,+2026_20.59.zip" \
      -q $q --finished --max-start-date 2026-01-01 --top-coverage 1.0 --unique-candidates --ext pdf \
      --annotation data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv
done
```
These are the runs behind the paper's numbers (`--unique-candidates`); run the loop
once more without it for the sensitivity check in step 4. Only responses with consent that started before
`--max-start-date` (default 2026-01-01) are used; `--finished` keeps the finished
ones (without it, only the unfinished ones). A response with several candidates
keeps an attribute only if all candidates agree on it; `--unique-candidates` keeps
only responses whose name has exactly one candidate email, recommended for SD4,
where homonyms can have different countries. `--annotation` (optional) prints the
name-match accuracy from step 2 on the compared responses; plots and metrics are
the same with or without it. Writes
`plots/inference/<id>_<name>_vs_metadata.pdf` (reported vs inferred
distribution, matched responses only; another folder with `--out-dir`) and
`results/tables/inference/<id>_<name>_vs_metadata_metrics.csv` (accuracy,
precision, recall and F1 with the self-report as ground truth) and
`..._confusion.csv` (counts, self-reported × inferred), both to another folder
with `--tables-dir`. `--unique-candidates` adds `_unique` to the names. "Prefer
not to disclose", "Multiple" and "Unknown" are shown in the plot but left out of
the metrics.

**4. Summarize for the paper.** `code/notebooks/4_inference_validation.ipynb`
reads only these tables and the annotation labels, so run step 3 for SD1, SD4 and
SD7, with `--unique-candidates` and once without it (for the sensitivity check).
It gives the link check, agreement per question (accuracy, Cohen's κ, baseline),
confusion matrices, per-country precision/recall, reported vs inferred shares, and
a paragraph for the paper generated from the numbers. Figures go to
`plots/inference/validation_*.pdf`, tables to
`results/tables/inference/validation_*.csv`.

## Project Structure

This project follows a modular structure to keep code, data, and results organized and separate:

```
PerceptionNetworkFairness/
├── code/                 # All source code
│   ├── libs/             # Source code (library modules)
│   │   ├── qualtrics/    # Qualtrics API client
│   │   ├── utils/        # Utility modules
│   │   └── README.md     # Documentation for source code organization
│   ├── notebooks/        # Jupyter notebooks for analysis
│   │   ├── _dev/         # Development notebooks (local only, not in git)
│   │   └── README.md     # Documentation for notebooks
│   └── scripts/          # Standalone scripts for automation
│       └── README.md     # Documentation for scripts
├── data/                              # Inputs (on Zenodo; a README per folder)
│   ├── external/country_indices/      # Third-party country indices
│   ├── raw/                           # OpenAlex institutions, university rankings
│   ├── survey/                        # Survey files (only labels/ is shared)
│   ├── cache/, temp/                  # Caches and scratch files (not shared)
│   └── README.md
├── results/                           # Outputs (on Zenodo)
│   ├── effects/                       # Model estimates behind Figures 2 and 3
│   ├── cultural_indices/              # Cultural dimensions per country
│   ├── countries/                     # Country indices and clusters
│   ├── tables/                        # Aggregated survey tables
│   ├── plots/                         # Paper and SI figures
│   └── README.md
├── tests/               # Unit and integration tests
│   └── README.md        # Documentation for testing
├── docs/                # Project documentation
│   └── README.md        # Documentation guidelines
├── config.conf          # Configuration file
├── .gitignore           # Git ignore rules
└── README.md            # This file
```

## Getting Started

**Requirements:**
- Python 3.14 or higher

Each directory contains a README.md file with specific guidelines and best practices. Please review them before contributing.

**Installation:**
```bash
pip install -r requirements.txt
```

### Configuration

The project requires a `config.conf` file in the root directory with the following structure:

```ini
# Project Configuration

[qualtrics]
config_path = /path/to/qualtrics/config/file/with/apikey/and/datacenter
survey_name = <name_of_the_survey>
file_upload_tag = QID<QUESTION_ID>_FILE_ID
```

### Directory Purposes

- **code/libs/**: Reusable Python modules and packages
- **code/notebooks/**: Jupyter notebooks for exploratory analysis and visualization
  - **code/notebooks/_dev/**: Development notebooks (quick and dirty experiments); local only, not in git
- **code/scripts/**: Standalone scripts for data processing and automation
- **data/**: Inputs, organized by source (see `data/README.md`; files on Zenodo)
- **results/**: Analysis outputs (see `results/README.md`; files on Zenodo)
- **tests/**: Unit and integration tests for code quality
- **docs/**: Project documentation and guides
