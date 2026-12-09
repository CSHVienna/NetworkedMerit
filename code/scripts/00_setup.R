############################################################
# 00_setup.R - shared setup, sourced by every other script
#  - sets the working directory to the repository root (folder with code/, data/ and results/)
#  - loads packages
#  - defines output folders, colours and the label vectors used in tables/figures
# Run the numbered scripts in order (or use run_all.R).
############################################################

# ---- project root ------------------------------------------------------------
local({
  starts <- c(tryCatch(dirname(rstudioapi::getSourceEditorContext()$path), error = function(e) NULL), getwd())
  for (d in starts[nzchar(starts)]) {
    for (i in 0:3) {                       # walk up from the script folder (code/scripts) to the repo root
      if (dir.exists(file.path(d, "code")) && dir.exists(file.path(d, "data"))) { setwd(d); return(invisible()) }
      d <- dirname(d)
    }
  }
  stop("Repository root not found - use setwd() to point to the folder that contains code/ and data/.")
})

# ---- packages ------------------------------------------------------------------
pkgs <- c("DBI", "duckdb", "data.table", "tidyverse", "lme4", "merDeriv", "sandwich",
          "margins", "performance", "fixest", "marginaleffects", "broom", "kableExtra", "psych")
missing_pkgs <- setdiff(pkgs, rownames(installed.packages()))
if (length(missing_pkgs)) stop("Please install: ", paste(missing_pkgs, collapse = ", "))
suppressPackageStartupMessages({
  library(DBI); library(duckdb); library(data.table)
  library(tidyverse)                       # dplyr, tidyr, readr, stringr, ggplot2, purrr, tibble
  library(lme4); library(merDeriv); library(sandwich); library(margins); library(performance)
  library(fixest); library(marginaleffects); library(broom); library(kableExtra)
})

# ---- files and folders ---------------------------------------------------------
survey_file  <- "data/raw/Perceptions of Network Fairness (final)_December 15, 2025_12.03.csv"  # not shared, see README
country_file <- "data/country_level/codebook_countries.csv"
country_map_file <- "data/country_level/qualtrics_country_codes.csv"   # Qualtrics code -> standardised country name / ISO3
indicator_file <- "data/country_level/country_indicators_paper.csv"

# sample for the SI descriptives and the sample composition table: "assigned" (6,031 assigned to the hiring experiment)
# or "analytic" (5,883 who also completed at least one vignette)
descriptive_sample <- "analytic"   # SI descriptive figures (SD*, SA*) and mobility counts
table_sample <- "analytic"          # sample composition table (Table A5)

dir_plot  <- "results/plot_data"
dir_tab   <- "results/tables"
dir_fig   <- "results/figures"
dir_work  <- "data/work"      # intermediate respondent-level objects; created locally, git-ignored, NEVER shared
for (d in c(dir_plot, dir_tab, dir_fig, dir_work)) dir.create(d, recursive = TRUE, showWarnings = FALSE)

# ---- colours -----------------------------------------------------------------
colors <- c("#33658A", "#F26419", "#86BBD8", "#2F4858", "#F6AE2D",
            "#758E4F", "#9B7E46", "#B56576", "#6B5B95")

# ---- the eight candidate signals ---------------------------------------------
# var     : variable in the long data
# values  : levels shown (coded as differences between candidate 1 and 2; see README)
# labels  : human-readable contrast labels (same order as values)
# mechanism / section : grouping used in Fig. 2, Fig. 3 and the SI tables
signals <- list(
  list(var = "ref", values = c("1", "-1"),
       labels = c("Referred by someone trusted", "Not referred by someone trusted"),
       mechanism = "Broker advantages", section = "Relational signals"),
  list(var = "prest", values = c("1", "-1"),
       labels = c("Worked with prestigious scholar", "Not worked with prestigious scholar"),
       mechanism = "Chaperone effects", section = "Relational signals"),
  list(var = "ethics", values = c("-1", "1"),
       labels = c("Not worked with unethical scholar", "Worked with unethical scholar"),
       mechanism = "Guilt by association", section = "Relational signals"),
  list(var = "gender_homo", values = c("Same gender", "Different gender"),
       labels = c("Same gender", "Different gender"),
       mechanism = "Gender homophily", section = "In-group signals"),
  list(var = "lives", values = c("1", "-1"),
       labels = c("Lives in same country", "Does not live in same country"),
       mechanism = "Location homophily", section = "In-group signals"),
  list(var = "graduated", values = c("1", "-1"),
       labels = c("Graduated highly ranked", "Not graduated highly ranked"),
       mechanism = "Institutional prestige", section = "Achievement signals"),
  list(var = "exp", values = c("2", "1", "-1", "-2"),
       labels = c("Much more experience", "More experience", "Less experience", "Much less experience"),
       mechanism = "Seniority", section = "Achievement signals"),
  list(var = "citations", values = c("2", "1", "-1", "-2"),
       labels = c("Much more citations", "More citations", "Less citations", "Much less citations"),
       mechanism = "Cumulative advantage", section = "Achievement signals")
)
section_order   <- c("Relational signals", "In-group signals", "Achievement signals")
mechanism_order <- vapply(signals, `[[`, "", "mechanism")
contrast_order  <- unlist(lapply(signals, `[[`, "labels"))

# model term -> readable label (term names as produced by glmer / fixest)
term_lookup <- tibble::tibble(
  var   = rep(vapply(signals, `[[`, "", "var"), lengths(lapply(signals, `[[`, "values"))),
  level = unlist(lapply(signals, `[[`, "values")),
  label = contrast_order
) %>% mutate(term = paste0(var, level))      # e.g. "ref1", "ref-1", "gender_homoSame gender"

# cultural dimensions: index variable, short name, label for tables/axes
dimensions <- tibble::tribble(
  ~index,                 ~key,             ~name,              ~axis,
  "universalism_index",   "universalism",   "universalism",     "Universalism (z; higher = more universalistic)",
  "collectivism_index",   "collectivism",   "collectivism",     "Collectivism (z; higher = more collectivistic)",
  "powerdistance_index",  "powerdistance",  "power distance",   "Power distance (z; higher = higher power distance)",
  "traditionalism_index", "wvs",            "traditionalism",   "Traditionalism (z; higher = more traditional)"
)

