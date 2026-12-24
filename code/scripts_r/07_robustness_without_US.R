############################################################
# 07_robustness_without_US.R
# SI robustness check: re-estimate the RQ1 (Fig. 2) and RQ2 (Fig. 3) models without
# respondents living in the United States (the largest country group, ~27% of the sample).
#  - same models, controls and country-clustered SEs as scripts 02 and 03
#  - country indices are kept as in the main analysis (not re-standardised), so
#    coefficients are directly comparable with the full-sample results
#  - BH correction applied across all 80 interaction tests, as in the main analysis
# Input : data/work/hiring_long.rds (01), results/pre/ame/fig2.csv (02),
#         results/pre/predicted_probabilities/fig3_pvalues_all_panels.csv (03)
# Output: results/pre/robustness/si_robustness_noUS_{ames,interactions}.csv ;
#         results/post/latex/robustness/si_table_robustness_noUS_{ames,interactions}.tex ;
#         plots/robustness/si_robustness_noUS_{ames,interactions}.pdf
############################################################
source("code/scripts_r/00_setup.R")
us_code <- 192                                   # Qualtrics code for the United States (SD4)
df_all <- readRDS(file.path(dir_work, "hiring_long.rds"))
df_long_hiring_long <- df_all %>% filter(is.na(country) | country != us_code)
cat("Without US:", n_distinct(df_long_hiring_long$response_id), "respondents |",
    nrow(df_long_hiring_long), "evaluations (full sample:", n_distinct(df_all$response_id), ")\n")

# ---- 1) RQ1: overall effects (same model as 02) --------------------------------------
model <- glmer(
  choice ~ gender_homo + lives + graduated + exp + citations + ref + prest + ethics + (1 | response_id),
  data = df_long_hiring_long, family = binomial(link = "logit"), nAGQ = 1,
  control = glmerControl(calc.derivs = TRUE, optimizer = "bobyqa", optCtrl = list(maxfun = 2e5)))
est_sample <- df_long_hiring_long[as.integer(rownames(model.frame(model))), ]
ns_rq1 <- est_sample %>% summarise(respondents = n_distinct(response_id),
                                   countries = n_distinct(country[!is.na(country) & country != -99]))

scores <- estfun.glmerMod(model)
if (nrow(scores) == nrow(est_sample)) {
  cluster_vec <- est_sample$country
} else {
  id_level <- unique(est_sample[, c("response_id", "country")])
  cluster_vec <- id_level$country[match(rownames(ranef(model)$response_id), id_level$response_id)]
}
vcov_country <- sandwich(model, bread = bread.glmerMod(model),
                         meat = meatCL(model, cluster = cluster_vec, type = "HC0", estfun = scores))
k <- length(fixef(model))
ame_noUS <- as_tibble(summary(margins(model, vcov = vcov_country[1:k, 1:k]))) %>%
  left_join(term_lookup %>% select(term, label), by = c("factor" = "term")) %>%
  filter(!is.na(label)) %>%
  transmute(label, AME_noUS = AME, lower_noUS = lower, upper_noUS = upper, p_noUS = p)

ame_full <- read.csv(file.path(dir_ame, "fig2.csv")) %>%
  filter(!is_header) %>% transmute(label = label_text, AME_full = AME, lower_full = lower, upper_full = upper)

ame_cmp <- as_tibble(ame_full) %>% left_join(ame_noUS, by = "label") %>%
  mutate(label = factor(label, levels = contrast_order),
         same_sign = sign(AME_full) == sign(AME_noUS),
         sig_full = lower_full > 0 | upper_full < 0, sig_noUS = p_noUS < .05) %>%
  arrange(label)
write.csv(ame_cmp, file.path(dir_robust, "si_robustness_noUS_ames.csv"), row.names = FALSE)
cat("RQ1 - same sign:", sum(ame_cmp$same_sign), "/", nrow(ame_cmp),
    "| significant full:", sum(ame_cmp$sig_full), "| significant without US:", sum(ame_cmp$sig_noUS),
    "| max |AME difference|:", round(max(abs(ame_cmp$AME_full - ame_cmp$AME_noUS)), 3), "\n")

# ---- 2) RQ2: cultural moderation (same models as 03) -----------------------------------
fit_fe <- function(moderator) fixest::feglm(
  as.formula(paste0("choice_num ~ (gender_homo + lives + graduated + exp + citations + ref + prest + ethics) * ",
                    moderator, " | response_id")),
  data = df_long_hiring_long, family = binomial(), cluster = ~ country)
models <- setNames(lapply(dimensions$index, fit_fe), dimensions$index)
panel_ids <- c("a_universalism", "b_collectivism", "c_power_distance", "d_traditionalism")

int_noUS <- bind_rows(lapply(seq_len(nrow(dimensions)), function(i) {
  v <- dimensions$index[i]
  broom::tidy(models[[v]]) %>%
    filter(str_detect(term, v), term != v) %>%
    mutate(term_signal = sub(paste0(":?", v, ":?"), "", term),
           Contrast = term_lookup$label[match(term_signal, term_lookup$term)],
           panel = panel_ids[i], dimension = dimensions$name[i]) %>%
    select(panel, dimension, Contrast, estimate_noUS = estimate, se_noUS = std.error, p_noUS = p.value)
})) %>%
  mutate(q_noUS = p.adjust(p_noUS, method = "BH"))
stopifnot(!anyNA(int_noUS$Contrast))

ns_rq2 <- sapply(dimensions$index, function(v) {
  d <- df_long_hiring_long %>% filter(!is.na(.data[[v]]))
  c(respondents = n_distinct(d$response_id), countries = n_distinct(d$country))
})
print(ns_rq2)

int_full <- read.csv(file.path(dir_predprob, "fig3_pvalues_all_panels.csv"), check.names = FALSE) %>%
  transmute(panel, Contrast, estimate_full = Estimate, se_full = `Robust SE`, p_full = p_value, q_full = q_value)

int_cmp <- as_tibble(int_full) %>% left_join(int_noUS, by = c("panel", "Contrast")) %>%
  mutate(same_sign = sign(estimate_full) == sign(estimate_noUS),
         sig_full_BH = q_full < .05, sig_noUS_BH = q_noUS < .05)
write.csv(int_cmp, file.path(dir_robust, "si_robustness_noUS_interactions.csv"), row.names = FALSE)

cat("RQ2 - same sign:", sum(int_cmp$same_sign), "/", nrow(int_cmp),
    "| significant (BH) full:", sum(int_cmp$sig_full_BH),
    "| without US:", sum(int_cmp$sig_noUS_BH),
    "| significant in both:", sum(int_cmp$sig_full_BH & int_cmp$sig_noUS_BH),
    "| lost without US:", sum(int_cmp$sig_full_BH & !int_cmp$sig_noUS_BH),
    "| new without US:", sum(!int_cmp$sig_full_BH & int_cmp$sig_noUS_BH), "\n")
int_cmp %>% filter(sig_full_BH != sig_noUS_BH) %>%
  select(dimension, Contrast, estimate_full, q_full, estimate_noUS, q_noUS) %>% as_tibble() %>% print(n = Inf, width = Inf)

# ---- 3) SI figures -----------------------------------------------------------------------
sample_cols <- c("Full sample" = colors[1], "Without US" = colors[2])

p_ame <- bind_rows(
  ame_cmp %>% transmute(label, sample = "Full sample", est = AME_full, lo = lower_full, hi = upper_full),
  ame_cmp %>% transmute(label, sample = "Without US", est = AME_noUS, lo = lower_noUS, hi = upper_noUS)) %>%
  mutate(label = factor(label, levels = rev(contrast_order))) %>%
  ggplot(aes(x = est, y = label, colour = sample)) +
  geom_vline(xintercept = 0, colour = "grey70") +
  geom_pointrange(aes(xmin = lo, xmax = hi), position = position_dodge(width = 0.6), size = 0.3) +
  scale_colour_manual(values = sample_cols, name = NULL) +
  labs(x = "AME (change in probability of selection)", y = NULL) +
  theme_minimal(base_size = 10) + theme(legend.position = "bottom")
ggsave(file.path(dir_robust_fig, "si_robustness_noUS_ames.pdf"), p_ame, width = 7, height = 7)

p_int <- bind_rows(
  int_cmp %>% transmute(dimension, Contrast, sample = "Full sample", est = estimate_full, se = se_full),
  int_cmp %>% transmute(dimension, Contrast, sample = "Without US", est = estimate_noUS, se = se_noUS)) %>%
  mutate(Contrast = factor(Contrast, levels = rev(contrast_order)),
         dimension = factor(dimension, levels = dimensions$name)) %>%
  ggplot(aes(x = est, y = Contrast, colour = sample)) +
  geom_vline(xintercept = 0, colour = "grey70") +
  geom_pointrange(aes(xmin = est - 1.96 * se, xmax = est + 1.96 * se),
                  position = position_dodge(width = 0.6), size = 0.25) +
  facet_wrap(~ dimension, nrow = 1) +
  scale_colour_manual(values = sample_cols, name = NULL) +
  labs(x = "Interaction coefficient (log-odds per 1 SD of the cultural index)", y = NULL) +
  theme_minimal(base_size = 9) + theme(legend.position = "bottom")
ggsave(file.path(dir_robust_fig, "si_robustness_noUS_interactions.pdf"), p_int, width = 12, height = 7)

# ---- 4) SI tables --------------------------------------------------------------------------
fmt_p <- function(p) ifelse(p < .001, "$<.001$", sprintf("%.3f", p))
tex_rows <- function(df, cols) apply(df[, cols], 1, function(r) paste0(paste(r, collapse = " & "), " \\\\"))

t1 <- ame_cmp %>% transmute(label = as.character(label),
                            full = sprintf("%.3f [%.3f, %.3f]", AME_full, lower_full, upper_full),
                            noUS = sprintf("%.3f [%.3f, %.3f]", AME_noUS, lower_noUS, upper_noUS))
writeLines(c("\\begin{table}[th!]", "\\centering",
  paste0("\\caption{\\textbf{Robustness check: overall effects without US respondents.} ",
         "Average marginal effects [95\\% CI] from the model in \\Cref{tab:si:tbl:base_ames}, estimated on the full ",
         "analytic sample and without respondents living in the United States ($N = ",
         format(ns_rq1$respondents, big.mark = ","), "$ respondents from $J = ", ns_rq1$countries, "$ countries).}"),
  "\\label{tab:si:tbl:robustness_noUS_ames}", "\\fontsize{8}{10}\\selectfont",
  "\\begin{tabular}[t]{lrr}", "\\toprule", "Contrast & Full sample & Without US\\\\", "\\midrule",
  tex_rows(t1, c("label", "full", "noUS")), "\\bottomrule", "\\end{tabular}", "\\end{table}"),
  file.path(dir_robust_tex, "si_table_robustness_noUS_ames.tex"))

t2 <- int_cmp %>%
  mutate(Contrast = factor(Contrast, levels = contrast_order), dimension = factor(dimension, levels = dimensions$name)) %>%
  arrange(dimension, Contrast) %>%
  transmute(dimension = as.character(dimension), Contrast = as.character(Contrast),
            full = sprintf("%.3f (%.3f)", estimate_full, se_full), qf = fmt_p(q_full),
            noUS = sprintf("%.3f (%.3f)", estimate_noUS, se_noUS), qn = fmt_p(q_noUS))
body <- unlist(lapply(dimensions$name, function(d) {
  rows <- t2 %>% filter(dimension == d)
  c(paste0("\\multicolumn{5}{l}{\\textit{\\textbf{", str_to_sentence(d), "}}} \\\\"),
    tex_rows(rows, c("Contrast", "full", "qf", "noUS", "qn")), "\\midrule")
}))
body <- body[-length(body)]
writeLines(c("\\begin{longtable}{lrrrr}",
  paste0("\\caption{\\textbf{Robustness check: cultural moderation without US respondents.} ",
         "Interaction coefficients (log-odds; robust SE in parentheses) between each signal and the cultural index, ",
         "from the respondent-fixed-effects models in \\Cref{fig:rq2}, estimated on the full analytic sample and without ",
         "respondents living in the United States. $q$: Benjamini--Hochberg adjusted $p$-values across all 80 interaction tests ",
         "within each sample.}\\label{tab:si:tbl:robustness_noUS_interactions}\\\\"),
  "\\toprule", "Contrast & Full sample & $q$ & Without US & $q$\\\\", "\\midrule", "\\endhead",
  body, "\\bottomrule", "\\end{longtable}"),
  file.path(dir_robust_tex, "si_table_robustness_noUS_interactions.tex"))
