############################################################
# run_all.R - reproduces the paper's analyses in order
# Scripts 01-03, 05 and 06 need the (unshared) Qualtrics export in data/survey/responses (see README).
# Script 04 only needs the intermediate files created by 01. Run from the repository root.
############################################################
scripts <- c("01_prepare_data.R",            # survey -> analysis data, country indices   (~ minutes)
             "02_rq1_overall_effects.R",     # Fig. 2, SI table of AMEs
             "03_rq2_cultural_moderation.R", # Fig. 3 values, p-values, SI predicted-probability tables
             "04_country_indices_SI.R",      # SI country tables, correlations
             "05_descriptives_SI.R",         # SI descriptive frequencies, mobility (5,883 sample)
             "06_sample_composition_table.R",  # SI sample composition table
             "07_robustness_without_US.R")     # SI robustness check without US respondents
for (s in scripts) { cat("\n=== ", s, " ===\n"); source(file.path("code", "scripts_r", s), echo = FALSE) }
