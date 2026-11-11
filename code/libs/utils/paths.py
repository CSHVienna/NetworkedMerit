"""Default locations of every input and output of the project.

All paths derive from the repository root (`ROOT`), so scripts and notebooks
run from any directory. They are only *defaults*: every script takes the paths
it reads and writes as command-line arguments.

Layout::

    data/       raw inputs (survey labels, survey exports, external country indices)
    results/    tables, by where they come from:
                  pre/    given to us (model estimates, aggregated survey tables);
                          read by the scripts, never written
                  post/   written by code/scripts/run_all.sh; safe to delete and rebuild
                  _*      never shared (_provisional/: stand-ins until the real
                          files arrive; _backups/)
    plots/      figures for the paper and the SI (all written by run_all.sh)
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # <root>/code/libs/utils/paths.py
CODE_DIR = ROOT / "code"
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
PRE_DIR = RESULTS_DIR / "pre"                        # given to us, only read
POST_DIR = RESULTS_DIR / "post"                      # written by run_all.sh
PLOTS_DIR = ROOT / "plots"

# --- data/ -----------------------------------------------------------------
SURVEY_DIR = DATA_DIR / "survey"
LABELS_DIR = SURVEY_DIR / "labels"                   # <question>.json answer labels
RESPONSES_DIR = SURVEY_DIR / "responses"             # Qualtrics exports
SURVEY_EXPORT = RESPONSES_DIR / "Perceptions+of+Network+Fairness+(final)_September+9,+2026_20.59.zip"
RESPONDENTS_METADATA_DIR = SURVEY_DIR / "respondents_metadata"
NAME_MATCH_FILE = RESPONDENTS_METADATA_DIR / "email_metadata_name_match.parquet"
TARGETED_METADATA = (SURVEY_DIR / "target"
                     / "emails_corresponding_authors_metadata_nonpublic.csv.tar.gz")
COUNTRY_CODES_FILE = LABELS_DIR / "qualtrics_country_codes.csv"
COUNTRY_INDICES_SOURCES = DATA_DIR / "external" / "country_indices"

# --- results/pre/: given to us, only read ------------------------------------
AME_DIR = PRE_DIR / "ame"                    # Figure 2
FIG2_FILE = AME_DIR / "fig2.csv"

PREDPROB_DIR = PRE_DIR / "predicted_probabilities"   # Figure 3 (full x range)
FIG3_VALUES_FILE = PREDPROB_DIR / "fig3_values_all_panels.csv"
FIG3_PVALUES_FILE = PREDPROB_DIR / "fig3_pvalues_all_panels.csv"
FIG3_COUNTRY_FILE = PREDPROB_DIR / "fig3_country_indices.csv"
# respondent mean -/+ 1 SD (SI tables): si_table_<dimension>_predicted_probabilities.csv
PREDPROB_VALUES_DIR = PRE_DIR / "predicted_probabilities_mean_sd"

CULTURAL_INDICES_DIR = PRE_DIR / "cultural_indices"   # country_<dimension>.csv
CORRELATIONS_DIR = CULTURAL_INDICES_DIR / "correlations"

RESPONDENTS_SUMMARY_DIR = PRE_DIR / "respondents_summary"   # aggregated survey counts
SI_FREQUENCIES = RESPONDENTS_SUMMARY_DIR / "SI_counts_descriptives_N5883.csv"
SI_MOBILITY = RESPONDENTS_SUMMARY_DIR / "SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv"

EMAILS_SUMMARY_DIR = PRE_DIR / "emails_summary"   # targeted authors, aggregated
TARGETED_CACHE = EMAILS_SUMMARY_DIR / "targeted_distributions_cache.csv"

# --- results/_provisional: stand-ins, never shared -------------------------------
PROVISIONAL_DIR = RESULTS_DIR / "_provisional"
BASE_AMES_FILE = PROVISIONAL_DIR / "base_ames.csv"                  # Table A7: AME, SE, p per contrast
BASE_MODEL_SUMMARY_FILE = PROVISIONAL_DIR / "base_model_summary.csv"   # Table A7: model summary

# --- results/post/: written by run_all.sh --------------------------------------
MULTIPLE_TESTING_DIR = POST_DIR / "multiple_testing"
FIG3_PVALUES_BH_FILE = MULTIPLE_TESTING_DIR / "fig3_pvalues_all_panels_bh.csv"

DESCRIPTIVES_DIR = POST_DIR / "descriptives"            # shares plotted in the SI
INFERENCE_VALIDATION_DIR = POST_DIR / "inference_validation"

LATEX_DIR = POST_DIR / "latex"
ATTRIBUTES_TABLES_DIR = LATEX_DIR / "conjoint_attributes"        # Table A1
AME_TABLES_DIR = LATEX_DIR / "average_marginal_effects"          # Table A7
PREDPROB_TABLES_DIR = LATEX_DIR / "predicted_probabilities"

COUNTRY_INDICES_DIR = POST_DIR / "country_indices"       # country indices and clusters
COUNTRY_INDICES_CACHE = COUNTRY_INDICES_DIR / "country_indices.parquet"
COUNTRY_INDICES_PLOTS_DIR = COUNTRY_INDICES_DIR / "plots"        # clusters report and heatmaps

# --- plots/ ----------------------------------------------------------------
AME_PLOTS_DIR = PLOTS_DIR / "ame"
PREDPROB_PLOTS_DIR = PLOTS_DIR / "predprob_culture"
CULTURAL_VALUES_PLOTS_DIR = PLOTS_DIR / "cultural_values"
DESCRIPTIVES_PLOTS_DIR = PLOTS_DIR / "descriptives"
INFERENCE_PLOTS_DIR = PLOTS_DIR / "inference"
