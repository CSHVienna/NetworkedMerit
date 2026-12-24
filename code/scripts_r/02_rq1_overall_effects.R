############################################################
# 02_rq1_overall_effects.R
# RQ1: overall effects of the eight candidate signals (Fig. 2, SI base-AME table)
#  - mixed-effects logit with respondent random intercept
#  - average marginal effects (AMEs; = AMCEs in a randomised conjoint design)
#    with country-clustered robust standard errors
# Input : data/work/hiring_long.rds (from 01_prepare_data.R)
# Output: results/pre/ame/fig2.csv, results/pre/ame_mean_se/si_table_base_ames{,_model_summary}.csv,
#         results/post/latex/average_marginal_effects/si_table_base_ames.tex
############################################################
source("code/scripts_r/00_setup.R")
df_long_hiring_long <- readRDS(file.path(dir_work, "hiring_long.rds"))

# ---- model -----------------------------------------------------------------------
model <- glmer(
  choice ~ gender_homo + lives + graduated + exp + citations + ref + prest + ethics +
    (1 | response_id),
  data = df_long_hiring_long, family = binomial(link = "logit"), nAGQ = 1,
  control = glmerControl(calc.derivs = TRUE, optimizer = "bobyqa", optCtrl = list(maxfun = 2e5))
)
summary(model)

# sample and fit statistics (reported in the SI)
base_est_sample <- df_long_hiring_long[as.integer(rownames(model.frame(model))), ]
base_ns <- base_est_sample %>%
  summarise(observations = n(), respondents = n_distinct(response_id), countries = n_distinct(country[country != -99]))  # excludes pseudo-group -99
base_re <- as.data.frame(VarCorr(model)) %>%
  filter(grp == "response_id") %>% summarise(respondent_variance = vcov, respondent_sd = sdcor)
base_fit <- tibble(logLik = as.numeric(logLik(model)), AIC = AIC(model), BIC = BIC(model))
print(base_ns); print(base_re); print(performance::icc(model)); print(performance::r2(model)); print(base_fit)

# ---- country-clustered robust variance (fixed effects only) -------------------------
scores <- estfun.glmerMod(model)
if (nrow(scores) == nrow(df_long_hiring_long)) {
  cluster_vec <- df_long_hiring_long$country
} else {   # scores are returned at the respondent level
  id_level <- unique(df_long_hiring_long[, c("response_id", "country")])
  cluster_vec <- id_level$country[match(rownames(ranef(model)$response_id), id_level$response_id)]
}
vcov_country <- sandwich(model, bread = bread.glmerMod(model),
                         meat = meatCL(model, cluster = cluster_vec, type = "HC0", estfun = scores))
n_fixed <- length(fixef(model))
vcov_fixed_only <- vcov_country[1:n_fixed, 1:n_fixed]
stopifnot(identical(colnames(vcov_fixed_only), names(fixef(model))))

ame <- summary(margins(model, vcov = vcov_fixed_only))

# ---- tidy AMEs with readable labels ------------------------------------------------
ame_tidy <- as_tibble(ame) %>%
  left_join(term_lookup %>% select(term, label), by = c("factor" = "term")) %>%
  left_join(tibble(label = contrast_order,
                   mechanism = rep(mechanism_order, lengths(lapply(signals, `[[`, "labels")))),
            by = "label") %>%
  filter(!is.na(label))
stopifnot(nrow(ame_tidy) == length(contrast_order))

# ---- Fig. 2 ------------------------------------------------------------------------
headers <- tibble(label_text = mechanism_order, AME = NA_real_, lower = NA_real_, upper = NA_real_,
                  effect_direction = NA_character_, is_header = TRUE)
plot_order <- unlist(lapply(signals, function(s) c(s$mechanism, s$labels)))

plot_data_final <- ame_tidy %>%
  transmute(label_text = label, AME, lower, upper,
            effect_direction = ifelse(AME > 0, "Positive", "Negative"), is_header = FALSE) %>%
  bind_rows(headers) %>%
  mutate(label_text = factor(label_text, levels = plot_order)) %>%
  arrange(label_text) %>%
  mutate(y_id = rev(row_number()),
         section = case_when(y_id > 19.5 ~ "Relational", y_id > 13.5 ~ "In-group", TRUE ~ "Achievement"))

write.csv(plot_data_final, file.path(dir_ame, "fig2.csv"))

# section_cols <- c("Relational" = "#1B5E20", "In-group" = "#6A1B9A", "Achievement" = "#1565C0")
# y_breaks <- plot_data_final$y_id
# label_cols  <- section_cols[plot_data_final$section]
# label_faces <- ifelse(plot_data_final$is_header, "bold", "plain")
# xlim_abs <- max(abs(c(plot_data_final$lower, plot_data_final$upper)), na.rm = TRUE)
# section_labels <- tibble(x = xlim_abs * 1.08, y = c(24, 16.5, 7),
#                          label = c("Relational\nsignals", "In-group\nsignals", "Achievement\nsignals"),
#                          section = c("Relational", "In-group", "Achievement"))
# est <- filter(plot_data_final, !is_header)

# p_fig2 <- ggplot() +
#   geom_vline(xintercept = 0, linewidth = 0.35, color = "grey70") +
#   geom_hline(yintercept = c(19.5, 13.5), linewidth = 0.5, color = "grey85") +
#   geom_hline(yintercept = est$y_id, linewidth = 0.2, color = "grey95") +
#   geom_errorbarh(data = est, aes(y = y_id, xmin = lower, xmax = upper, color = effect_direction),
#                  height = 0.18, linewidth = 0.65) +
#   geom_point(data = est, aes(x = AME, y = y_id, color = effect_direction), size = 2.5) +
#   geom_text(data = section_labels, aes(x = x, y = y, label = label, color = section),
#             hjust = 0, fontface = "bold", size = 4) +
#   scale_y_continuous(breaks = y_breaks, labels = as.character(plot_data_final$label_text),
#                      expand = expansion(mult = c(0.01, 0.01))) +
#   scale_x_continuous(limits = c(-xlim_abs * 1.08, xlim_abs * 1.35), expand = expansion(mult = c(0.03, 0.03))) +
#   scale_color_manual(values = c(Positive = colors[1], Negative = colors[2], section_cols),
#                      na.value = "transparent") +
#   labs(x = "AME (change in probability of selection)", y = NULL) +
#   coord_cartesian(clip = "off") +
#   theme_minimal(base_size = 11) +
#   theme(legend.position = "none", panel.grid.major.y = element_blank(), panel.grid.minor = element_blank(),
#         axis.text.y = element_text(size = 10, color = label_cols, face = label_faces),
#         axis.title.x = element_text(margin = margin(t = 8)))
# print(p_fig2)
# ggsave(file.path(dir_fig_ame, "hiring_base.pdf"), p_fig2, height = 9, width = 9, dpi = 600)

# ---- SI table: all AMEs (same layout as the predicted-probability tables) -------------------------
ame_tbl <- ame_tidy %>%
  mutate(p_value = ifelse(p < .001, "$< .001$", sprintf("%.3f", p)),
         AME_s = sprintf("%.3f", AME), SE_s = sprintf("%.3f", SE)) %>%
  select(label, AME_s, SE_s, p_value)

row_of <- function(lbl) { r <- ame_tbl[ame_tbl$label == lbl, ]; paste0(" & ", lbl, " & ", r$AME_s, " & ", r$SE_s, " & ", r$p_value, "\\\\") }
out <- c("\\begin{table}[th!]", "\\centering",
  paste0("\\caption{\\textbf{Results of the model estimating the effects of candidate characteristics on hiring decisions.} ",
         "Average marginal effects are based on a mixed-effects logistic regression model with respondent random intercepts. ",
         "Standard errors are cluster-robust by country. Reference categories are gender-neutral candidate profile, same-country residence, ",
         "same university-rank status, same experience level, same citation count, same referral status, same prestigious-collaboration status, ",
         "and same unethical-collaboration status. Estimates are based on $N = ", format(base_ns$respondents, big.mark = ","),
         "$ respondents from $J = ", base_ns$countries, "$ countries.}"),
  "\\label{tab:si:tbl:base_ames}", "\\fontsize{8}{10}\\selectfont", "\\begin{tabular}[t]{llrrr}", "\\toprule",
  "Mechanism & Contrast & AME & SE & \\textit{p}\\\\", "\\midrule", "")
for (si in seq_along(section_order)) {
  if (si > 1) out <- c(out, "", "\\midrule")
  out <- c(out, paste0("\\multicolumn{5}{l}{\\textit{\\textbf{", section_order[si], "}}} \\\\"), "\\midrule", "")
  mechs <- mechanism_order[vapply(signals, function(z) z$section, "") == section_order[si]]
  for (mi in seq_along(mechs)) {
    labs <- signals[[match(mechs[mi], mechanism_order)]]$labels
    lab <- paste0("\\multirow[t]{-", length(labs) - (length(labs) > 2) * 0, "}{*}{\\raggedright\\arraybackslash ", mechs[mi], "}")
    rows <- vapply(labs, row_of, "")
    k <- length(rows)
    out <- c(out, rows[-k], sub("^ &", paste0(lab, " &"), rows[k]))
    if (mi < length(mechs)) out <- c(out, "\\cmidrule{1-5}", "")
  }
}
fit <- tibble(
  `Respondent random-intercept variance` = sprintf("%.3f", base_re$respondent_variance),
  `Respondent random-intercept SD` = sprintf("%.3f", base_re$respondent_sd),
  `Respondent-level ICC` = sprintf("%.3f", performance::icc(model)$ICC_adjusted),
  `Marginal $R^2$` = sprintf("%.3f", performance::r2(model)$R2_marginal),
  `Conditional $R^2$` = sprintf("%.3f", performance::r2(model)$R2_conditional),
  `Log likelihood` = formatC(base_fit$logLik, format = "f", digits = 1, big.mark = ","),
  AIC = formatC(base_fit$AIC, format = "f", digits = 1, big.mark = ","),
  BIC = formatC(base_fit$BIC, format = "f", digits = 1, big.mark = ","))
out <- c(out, "\\bottomrule", "\\midrule", "\\multicolumn{5}{l}{\\textit{\\textbf{Model summary}}} \\\\",
         paste0(names(fit), " & \\multicolumn{4}{r}{", unlist(fit), "} \\\\"),
         "\\end{tabular}", "\\end{table}")
writeLines(out, file.path(dir_tex_ame, "si_table_base_ames.tex"))

# CSVs with every number in the SI AME table (Table A7)
ame_tidy %>%
  mutate(section = vapply(signals, `[[`, "", "section")[match(mechanism, mechanism_order)],
         label = factor(label, levels = contrast_order)) %>%
  arrange(label) %>%
  transmute(section, mechanism, contrast = label, AME, SE, z, p, conf.low = lower, conf.high = upper) %>%
  write.csv(file.path(dir_ame_se, "si_table_base_ames.csv"), row.names = FALSE)
tibble(statistic = c("Respondents (N)", "Countries (J)", "Observations", names(fit)),
       value = c(base_ns$respondents, base_ns$countries, base_ns$observations, unlist(fit))) %>%
  write.csv(file.path(dir_ame_se, "si_table_base_ames_model_summary.csv"), row.names = FALSE)
