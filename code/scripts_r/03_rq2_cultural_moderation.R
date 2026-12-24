############################################################
# 03_rq2_cultural_moderation.R
# RQ2: do the signal effects vary with the country's cultural context?
#  - respondent-fixed-effects logit (fixest::feglm), SEs clustered by country,
#    one model per cultural dimension (signal x dimension interactions)
#  - Fig. 3: predicted probabilities across the dimension (panels a-d)
#  - interaction p-values, Benjamini-Hochberg adjusted across all 80 tests (solid line if q < .05, faded otherwise)
#  - SI tables: predicted probabilities at mean -1 SD / mean / mean +1 SD
# Input : data/work/hiring_long.rds (from 01_prepare_data.R)
# Output: results/pre/predicted_probabilities/{fig3_values_all_panels,fig3_pvalues_all_panels,
#         uni_v4,col_v5,power_v4,wvs_v5}.csv ;
#         results/pre/predicted_probabilities_mean_sd/si_table_*_predicted_probabilities.csv ;
#         results/post/latex/predicted_probabilities/si_table_*_predicted_probabilities.tex
############################################################
source("code/scripts_r/00_setup.R")
df_long_hiring_long <- readRDS(file.path(dir_work, "hiring_long.rds"))

# ---- 1) models: one per dimension ---------------------------------------------------
fit_fe <- function(moderator) {
  fixest::feglm(
    as.formula(paste0("choice_num ~ (gender_homo + lives + graduated + exp + citations + ref + prest + ethics) * ",
                      moderator, " | response_id")),
    data = df_long_hiring_long, family = binomial(), cluster = ~ country)
}
models <- setNames(lapply(dimensions$index, fit_fe), dimensions$index)

# ---- 2) predicted probabilities ----------------------------------------------------
# one signal (spec) at given moderator values; SEs clustered by country
get_pred <- function(model, moderator, moderator_vals, spec) {
  args <- list(model = model, grid_type = "counterfactual")
  args[[moderator]] <- moderator_vals
  args[[spec$var]]  <- factor(spec$values, levels = levels(df_long_hiring_long[[spec$var]]))
  avg_predictions(model, newdata = do.call(datagrid, args),
                  by = c(moderator, spec$var), type = "response", vcov = ~ country) %>%
    as_tibble() %>%
    mutate(value_chr = as.character(.data[[spec$var]]),
           contrast_label = spec$labels[match(value_chr, spec$values)],
           facet_label = spec$mechanism)
}
get_pred_all <- function(moderator, moderator_vals)
  map_dfr(signals, ~ get_pred(models[[moderator]], moderator, moderator_vals, .x))

mod_seq <- function(v) seq(min(df_long_hiring_long[[v]], na.rm = TRUE),
                           max(df_long_hiring_long[[v]], na.rm = TRUE), length.out = 20)

pred_plot <- setNames(lapply(dimensions$index, function(v) get_pred_all(v, mod_seq(v))), dimensions$index)

panel_files <- c(universalism_index = "uni_v4.csv", collectivism_index = "col_v5.csv",
                 powerdistance_index = "power_v4.csv", traditionalism_index = "wvs_v5.csv")
for (v in names(panel_files)) write.csv(pred_plot[[v]], file.path(dir_predprob, panel_files[[v]]))

panel_ids <- c("a_universalism", "b_collectivism", "c_power_distance", "d_traditionalism")
fig3_values <- bind_rows(lapply(seq_len(nrow(dimensions)), function(i) {
  pred_plot[[dimensions$index[i]]] %>%
    rename(x = all_of(dimensions$index[i])) %>%
    transmute(panel = panel_ids[i], x_axis = dimensions$axis[i], x, facet_label, contrast_label,
              level = value_chr, estimate, std.error, conf.low, conf.high)
}))
write.csv(fig3_values, file.path(dir_predprob, "fig3_values_all_panels.csv"), row.names = FALSE)

# x range per panel (expect about +/- 2)
fig3_values %>% group_by(panel) %>%
  summarise(min_x = min(x), max_x = max(x), n_rows = n()) %>% as_tibble() %>% print(n = Inf, width = Inf)

# ---- 3) interaction p-values -------------------------------------------------------
label_interactions <- function(model, moderator) {
  broom::tidy(model, conf.int = FALSE) %>%
    filter(str_detect(term, moderator), term != moderator) %>%
    mutate(
      term_signal = sub(paste0(":?", moderator, ":?"), "", term),   # e.g. "ref1", "gender_homoSame gender"
      Predictor = case_when(
        str_detect(term, "gender_homo") ~ "Gender homophily",
        str_detect(term, "lives")       ~ "Location homophily",
        str_detect(term, "graduated")   ~ "Institutional prestige",
        str_detect(term, "exp")         ~ "Work experience",
        str_detect(term, "citations")   ~ "Citation count",
        str_detect(term, "ref")         ~ "Trusted referral",
        str_detect(term, "prest")       ~ "Prestigious collaboration",
        str_detect(term, "ethics")      ~ "Unethical collaboration"),
      Contrast = term_lookup$label[match(term_signal, term_lookup$term)],
      p = ifelse(p.value < .001, "< .001", sprintf("%.3f", p.value))
    ) %>%
    select(Predictor, Contrast, Estimate = estimate, `Robust SE` = std.error, z = statistic, p, p_value = p.value)
}
fig3_pvalues <- bind_rows(lapply(seq_len(nrow(dimensions)), function(i)
  label_interactions(models[[dimensions$index[i]]], dimensions$index[i]) %>%
    mutate(panel = panel_ids[i], .before = 1)))
stopifnot(!anyNA(fig3_pvalues$Contrast))      # every interaction term must map to a label
# Benjamini-Hochberg (FDR) correction across all interaction tests in Fig. 3 (all four panels jointly)
fig3_pvalues <- fig3_pvalues %>%
  mutate(q_value = p.adjust(p_value, method = "BH"),
         p_BH = ifelse(q_value < .001, "< .001", sprintf("%.3f", q_value)),
         significant_raw = p_value < .05, significant_BH = q_value < .05)
cat("Interaction tests:", nrow(fig3_pvalues), "| significant raw:", sum(fig3_pvalues$significant_raw),
    "| significant after BH:", sum(fig3_pvalues$significant_BH), "\n")
write.csv(fig3_pvalues, file.path(dir_predprob, "fig3_pvalues_all_panels.csv"), row.names = FALSE)

# ---- 4) SI tables: predicted probabilities at low / mean / high ------------------------
# LaTeX writer for the SI predicted-probability tables (section headers, grouped mechanisms)
write_pred_tex <- function(wide, caption, label, file) {
  row <- function(d, i) paste0(" & ", d$Contrast[i], " & ", d$Low[i], " & ", d$Mean[i], " & ", d$High[i], "\\\\")
  out <- c("\\begin{table}[!h]", "\\centering",
           paste0("\\caption{\\label{", label, "}", caption, "}"),
           "\\centering", "\\fontsize{8}{10}\\selectfont", "\\begin{tabular}[t]{llccc}", "\\toprule",
           "Mechanism & Contrast & Low & Mean & High\\\\", "\\midrule", "")
  for (si in seq_along(section_order)) {
    sec <- section_order[si]
    if (si > 1) out <- c(out, "", "\\midrule")
    out <- c(out, paste0("\\multicolumn{5}{l}{\\textit{\\textbf{", sec, "}}} \\\\"), "\\midrule", "")
    mechs <- mechanism_order[mechanism_order %in% as.character(wide$Mechanism[wide$section == sec])]
    for (mi in seq_along(mechs)) {
      d <- wide[as.character(wide$Mechanism) == mechs[mi], ]
      lab <- paste0("\\multirow[t]{-2}{*}{\\raggedright\\arraybackslash ", mechs[mi], "}")
      out <- c(out, if (nrow(d) == 2) c(row(d, 1), lab, row(d, 2))
                    else c(row(d, 1), row(d, 2), lab, row(d, 3), "\\addlinespace", row(d, 4)))
      if (mi < length(mechs)) out <- c(out, "\\cmidrule{1-5}", "")
    }
  }
  writeLines(c(out, "\\bottomrule", "\\end{tabular}", "\\end{table}"), file)
}

make_pred_table <- function(i) {
  v    <- dimensions$index[i]; key <- dimensions$key[i]; nm <- dimensions$name[i]
  m    <- mean(df_long_hiring_long[[v]], na.rm = TRUE)
  s    <- sd(df_long_hiring_long[[v]],   na.rm = TRUE)
  vals <- c(Low = m - s, Mean = m, High = m + s)

  pp <- get_pred_all(v, vals)
  # CSV with every number in the SI table (moderator value at mean -1 SD / mean / +1 SD)
  pp %>%
    mutate(moderator_value = .data[[v]],
           moderator_level = names(vals)[sapply(moderator_value, function(x) which.min(abs(x - vals)))]) %>%
    transmute(dimension = nm, mechanism = facet_label, contrast = contrast_label, moderator_level,
              moderator_value, sample_mean = m, sample_sd = s,
              estimate, std.error, conf.low, conf.high) %>%
    write.csv(file.path(dir_predprob_sd, paste0("si_table_", key, "_predicted_probabilities.csv")), row.names = FALSE)

  wide <- pp %>%
    mutate(
      cell = sprintf("\\makecell{%.3f\\\\(%.3f)}", estimate, std.error)) %>%
    rowwise() %>%
    mutate(moderator_level = names(vals)[which.min(abs(.data[[v]] - vals))]) %>%
    ungroup() %>%
    left_join(tibble(facet_label = mechanism_order,
                     section = vapply(signals, `[[`, "", "section")), by = "facet_label") %>%
    transmute(section = factor(section, levels = section_order),
              Mechanism = factor(facet_label, levels = mechanism_order),
              Contrast  = factor(contrast_label, levels = contrast_order),
              moderator_level = factor(moderator_level, levels = c("Low", "Mean", "High")), cell) %>%
    arrange(section, Mechanism, Contrast, moderator_level) %>%
    pivot_wider(names_from = moderator_level, values_from = cell)

  n_used <- df_long_hiring_long %>%
    filter(if_all(all_of(c(v, "choice_num", "gender_homo", "lives", "graduated", "exp",
                           "citations", "ref", "prest", "ethics")), ~ !is.na(.x))) %>%
    summarise(respondents = n_distinct(response_id), countries = n_distinct(country))

  caption <- paste0(
    "\\textbf{Predicted probabilities of candidate selection by ", nm, ".} ",
    "Entries are predicted probabilities with country-cluster robust standard errors in parentheses. ",
    "Low, mean, and high ", nm, " correspond to one standard deviation below the mean, ",
    "the mean, and one standard deviation above the mean of the ", nm, " index. ",
    "Estimates are based on $N = ", format(n_used$respondents, big.mark = ","), "$ respondents ",
    "from $J = ", n_used$countries, "$ countries.")
  write_pred_tex(wide, caption, paste0("tab:si:tbl:", key, "_predicted_probabilities"),
                 file.path(dir_tex_predprob, paste0("si_table_", key, "_predicted_probabilities.tex")))
  invisible(wide)
}
for (i in seq_len(nrow(dimensions))) make_pred_table(i)
