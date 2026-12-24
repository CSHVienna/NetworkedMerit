############################################################
# 04_country_indices_SI.R
# SI material on the country-level indices (aggregate output only)
#   - ranked LaTeX tables of the country values (universalism, collectivism, power distance, traditionalism)
#   - correlation tables among the indicators and among the four dimensions (CSV)
# Input : data/work/country_level.rds (from 01_prepare_data.R)
# Output: results/post/latex/country_indices/si_table_country_*_means.tex ;
#         results/pre/cultural_indices/correlations/si_correlations_{indicators,dimensions}.csv ;
#         results/pre/cultural_indices/country_{universalism,collectivism,power_distance,traditionalism}.csv
############################################################
source("code/scripts_r/00_setup.R")
country_level <- readRDS(file.path(dir_work, "country_level.rds")) %>% filter(!is.na(country_name))

# ---- 1) ranked tables ---------------------------------------------------------------------
make_index_table <- function(data, index_col, pretty_name, file_stem) {
  tab <- data %>%
    filter(!is.na(.data[[index_col]])) %>%
    arrange(desc(.data[[index_col]])) %>%
    transmute(Rank = row_number(), Country = country_name, N = n_respondents,
              Value = sprintf("%.2f", .data[[index_col]]))
  tex <- kbl(tab, format = "latex", booktabs = TRUE, longtable = TRUE,
             col.names = c("Rank", "Country", "N", pretty_name),
             caption = paste0("Country-level values of the ", tolower(pretty_name),
                              " index (z-scored across countries), ordered from highest to lowest."),
             label = paste0("tab:si:tbl:country_", file_stem, "_means"),
             align = c("r", "l", "r", "r"), escape = TRUE) %>%
    kable_styling(latex_options = "repeat_header", font_size = 8)
  cat(tex, file = file.path(dir_tex_country, paste0("si_table_country_", file_stem, "_means.tex")))
  invisible(tab)
}
make_index_table(country_level, "universalism_index",   "Universalism",   "universalism")
make_index_table(country_level, "collectivism_index",   "Collectivism",   "collectivism")
make_index_table(country_level, "powerdistance_index",  "Power distance", "powerdistance")
make_index_table(country_level, "traditionalism_index", "Traditionalism", "traditionalism")

# ---- 2) correlation tables ------------------------------------------------------------------
# NB: the SI correlation tables use the RAW WVS traditional-secular score
#     (higher = more secular-rational), i.e. the opposite sign of the traditionalism index.
ind <- country_level %>%
  transmute(`Absence of corruption` = wjp_rol_absence_of_corruption,
            `Rule of law`           = owid_rule_of_law,
            Democracy               = eiu_democracy_index,
            Collectivism            = -hofstede_idv,
            `Power distance`        = hofstede_pdi,
            `Traditional-secular values` = wvs_traditional_vs_secular)
cor_indicators <- round(cor(ind, use = "pairwise.complete.obs"), 2)
cat("Table 1: pairwise correlations; countries with any indicator:", sum(rowSums(!is.na(ind)) > 0), "\n")
write.csv(cor_indicators, file.path(dir_cor, "si_correlations_indicators.csv"))

dims <- country_level %>%
  transmute(Universalism = universalism_index, Collectivism = collectivism_index,
            `Power distance` = powerdistance_index,
            `Traditional-secular values` = -traditionalism_index) %>%   # raw direction, as in the SI
  filter(complete.cases(.))
cor_dimensions <- round(cor(dims), 2)
cat("Table 2: countries with all four indices:", nrow(dims), "\n")
write.csv(cor_dimensions, file.path(dir_cor, "si_correlations_dimensions.csv"))

# ---- 3) country files for the maps / bar plots (raw + z-scored values as used in the models) ----------------
out_dir <- dir_cultural
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
cl <- country_level %>% mutate(country = country_name)
idv_max <- max(read_csv(indicator_file, show_col_types = FALSE)$hofstede_idv, na.rm = TRUE)   # collectivism raw = max(IDV) - IDV

cl %>% transmute(country, n_respondents,
                 absence_of_corruption_raw_wjp = round(wjp_rol_absence_of_corruption, 4),
                 rule_of_law_raw_owid = owid_rule_of_law, democracy_index_raw_eiu = eiu_democracy_index,
                 absence_of_corruption_z = round(scale(wjp_rol_absence_of_corruption)[, 1], 4),
                 rule_of_law_z = round(scale(owid_rule_of_law)[, 1], 4),
                 democracy_z = round(scale(eiu_democracy_index)[, 1], 4),
                 universalism_index_z_model = round(universalism_index, 4)) %>%
  arrange(desc(universalism_index_z_model)) %>% write_csv(file.path(out_dir, "country_universalism.csv"))
cl %>% transmute(country, n_respondents, hofstede_idv_raw = hofstede_idv,
                 `collectivism_raw_(91-IDV)` = idv_max - hofstede_idv,
                 collectivism_z_model = round(collectivism_index, 4)) %>%
  arrange(desc(collectivism_z_model)) %>% write_csv(file.path(out_dir, "country_collectivism.csv"))
cl %>% transmute(country, n_respondents, hofstede_pdi_raw = hofstede_pdi,
                 power_distance_z_model = round(powerdistance_index, 4)) %>%
  arrange(desc(power_distance_z_model)) %>% write_csv(file.path(out_dir, "country_power_distance.csv"))
cl %>% transmute(country, n_respondents,
                 `wvs_traditional_secular_raw (higher = more secular)` = wvs_traditional_vs_secular,
                 `traditionalism_index_z_model (higher = more traditional)` = round(traditionalism_index, 4)) %>%
  arrange(desc(`traditionalism_index_z_model (higher = more traditional)`)) %>%
  write_csv(file.path(out_dir, "country_traditionalism.csv"))
