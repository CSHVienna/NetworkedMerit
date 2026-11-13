#!/usr/bin/env bash
# Rebuild every figure and table of the paper and the SI, in order.
#
#   FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts/run_all.sh            # writes to plots/ and results/post/
#   FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts/run_all.sh /tmp/out   # writes below /tmp/out
#
# FIG2_VERSION and FIG3_VERSION are required: the version of each paper figure, used
# only in its file name (..._v<N>.pdf), not its look. Without them nothing runs.
#
# Inputs are always read from data/, results/pre/ and results/_provisional (see
# README.md); nothing is written there. Everything this script writes goes to
# plots/ and results/post/ (or below the folder given), so a clean rerun is
#   rm -r plots results/post/ && FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts/run_all.sh
# Run build_targeted_cache.py once first: it writes results/pre/emails_summary/
# targeted_distributions_cache.csv, which step 6 reads.
# Not included: annotate_name_matches.py (interactive), build_survey_country_codes.py
# and the Qualtrics / OpenAlex batch scripts (data collection, need API access).
set -euo pipefail

# Version of each paper figure (required): plots/ame/ame_plot_overall_v<FIG2_VERSION>.pdf,
# plots/predprob_culture/pred_supergroups_RQ2-5_v<FIG3_VERSION>[_sd<style>].pdf
# (Figure 2 is written twice: without and with signal IDs, ..._v<FIG2_VERSION>_ids.pdf)
missing=()
for v in FIG2_VERSION FIG3_VERSION; do
  [[ "${!v:-}" =~ ^[0-9]+$ ]] || missing+=("$v")
done
if (( ${#missing[@]} )); then
  echo "WARNING: ${missing[*]} not set (or not a number); nothing was run." >&2
  echo "Pass the version of each figure, e.g." >&2
  echo "  FIG2_VERSION=5 FIG3_VERSION=23 bash code/scripts/run_all.sh" >&2
  echo "(the paper currently includes ame_plot_overall_v5.pdf and pred_supergroups_RQ2-5_v23_sdbox.pdf)" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${1:-$ROOT}"
PY="${PYTHON:-python}"
S="$ROOT/code/scripts"
P="$OUT/plots"
R="$OUT/results"
TEX="$R/post/latex"
BH="$R/post/multiple_testing/fig3_pvalues_all_panels_bh.csv"
cd "$ROOT"

step() { echo; echo "=== $*"; }

step "SI: conjoint attributes table (A1)"
"$PY" "$S/build_attributes_table.py" --out-dir "$TEX/conjoint_attributes"

step "Figure 2: overall AMEs (without and with signal IDs), and their SI table (A7)"
"$PY" "$S/plot_AME_overall.py" --version "$FIG2_VERSION" --out-dir "$P/ame"
"$PY" "$S/plot_AME_overall.py" --version "$FIG2_VERSION" --out-dir "$P/ame" --signal-ids
"$PY" "$S/build_ame_table.py" --out-dir "$TEX/average_marginal_effects"

step "Figure 3: predicted probabilities (respondent mean +- 1 SD as box = paper, strip, brackets, shade; then plain)"
# the script's defaults are the paper figure (box)
FIG3=(--version "$FIG3_VERSION" --out-dir "$P/predprob_culture")
for style in box strip brackets shade; do
  "$PY" "$S/plot_AME_culture.py" "${FIG3[@]}" --sd-range-style "$style"
done
"$PY" "$S/plot_AME_culture.py" "${FIG3[@]}" --no-show-sd-range

step "SI: summary of Figure 3 (change per line: respondent mean +- 1 SD and full range; uncorrected and BH)"
for range in sd full; do
  "$PY" "$S/plot_AME_culture_summary.py" --range "$range" --out-dir "$P/predprob_culture"
  "$PY" "$S/plot_AME_culture_summary.py" --range "$range" --bh --out-dir "$P/predprob_culture"
done

step "SI: multiple-testing correction of Figure 3, predicted-probability tables"
"$PY" "$S/build_multiple_testing.py" --out "$BH" --out-dir "$P/predprob_culture"
"$PY" "$S/build_predprob_tables.py" --pvalues-file "$BH" --out-dir "$TEX/predicted_probabilities"

step "SI: cultural values per country"
"$PY" "$S/plot_cultural_values.py" --out-dir "$P/cultural_values"

step "SI: survey descriptives"
DESC=(--keep-unanswered --out-dir "$P/descriptives" --tables-dir "$R/post/descriptives")
"$PY" "$S/plot_survey_descriptives.py" SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 "${DESC[@]}"
"$PY" "$S/plot_survey_descriptives.py" SD3_SD4 "${DESC[@]}" --mobility-top 25 --mobility-others \
    --mobility-annotate "United States" Australia Canada Italy Germany India
"$PY" "$S/plot_survey_descriptives.py" SD3_SD4 "${DESC[@]}" --mobility-top 25 --mobility-others \
    --mobility-sideways

step "SI: reported vs inferred demographics, and their validation"
for q in SD1 SD4 SD7; do
  for unique in "" "--unique-candidates"; do
    "$PY" "$S/batch_compare_reported_vs_inferred_demographics.py" -q "$q" --finished \
        --top-coverage 1.0 $unique --out-dir "$P/inference" --tables-dir "$R/post/inference_validation" \
        --annotation data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv
  done
done
"$PY" "$S/build_inference_validation.py" --tables-dir "$R/post/inference_validation" --out-dir "$P/inference"

step "Country indices: clusters, correlations, report"
"$PY" "$S/build_country_indices.py" --out-dir "$R/post/country_indices" \
    --cache-file "$R/post/country_indices/country_indices.parquet"

echo; echo "Done: figures in $P, tables in $R/post/"
