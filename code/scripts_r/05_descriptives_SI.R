############################################################
# 05_descriptives_SI.R
# Frequency tables for the SI descriptive figures (SD1, SD2, SD3, SD4, SD7, SD8, SA1, SA3) and mobility counts.
# SD2 (birth year) is a Qualtrics index: year = 1899 + code (84 = 1983).
# Sample (same for ALL descriptives and the sample composition table): the analytic sample, i.e. respondents who
# consented, are eligible, answered SD1, were assigned to the hiring experiment (FL_79) and evaluated at least one vignette.
# Needs data/work/hiring_long.rds from 01_prepare_data.R
# Values are Qualtrics codes (-99 = seen but left blank; "No answer (not reached)" = question never reached).
# Input : survey export (not shared)
# Output: results/pre/respondents_summary/SI_counts_descriptives_N<N>.csv, SI_mobility_SD3_birth_vs_SD4_residence_N<N>.csv
############################################################
source("code/scripts_r/00_setup.R")

con <- dbConnect(duckdb())
dbExecute(con, sprintf("
CREATE OR REPLACE VIEW big_v AS SELECT * FROM read_csv('%s', delim=',', quote='\"', escape='\"', header=true,
  skip=1, all_varchar=true, ignore_errors=true, null_padding=true, max_line_size=10000000,
  normalize_names=true, strict_mode=false);", survey_file))
nm <- names(dbGetQuery(con, "SELECT * FROM big_v LIMIT 0"))
pick <- function(p) { x <- grep(p, nm, value = TRUE); x[!grepl("_text$", x) & !grepl("^[a-z0-9]+_do_", x)] }   # drop free text and display-order columns (not "..._do_you_...")
vars <- c(pick("^(sd1|sd2|sd3|sd4|sd8|sa3)_"), pick("^sd7_"), pick("^sa1_\\d+_"))
flt  <- c(pick("^consent_1_"), pick("^consent_2_"), grep("^fl_53_do_fl_79", nm, value = TRUE))
d <- dbGetQuery(con, sprintf("SELECT response_id, %s FROM big_v", paste0('"', unique(c(flt, vars)), '"', collapse = ", ")))
dbDisconnect(con, shutdown = TRUE)

sd1 <- grep("^sd1_", names(d), value = TRUE)[1]
d <- d %>% filter(.data[[flt[1]]] == "1", .data[[flt[2]]] == "1", !is.na(.data[[sd1]]), .data[[sd1]] != "",
                  .data[[flt[3]]] == "1")
cat("Assigned to the hiring experiment:", nrow(d), "\n")   # 6,031
if (descriptive_sample == "analytic") {            # set in 00_setup.R
  analytic_ids <- readRDS(file.path(dir_work, "hiring_long.rds")) %>% distinct(response_id) %>% pull(response_id)
  d <- d %>% filter(response_id %in% analytic_ids)
}
N <- nrow(d)

freqs <- d %>%
  select(response_id, all_of(vars)) %>%
  pivot_longer(-response_id, names_to = "variable", values_to = "value") %>%
  mutate(value = if_else(is.na(value) | value == "", "No answer (not reached)", value)) %>%
  count(variable, value, name = "n") %>%
  mutate(pct_of_N = round(100 * n / N, 1), N = N) %>%
  arrange(variable, desc(n))
write_csv(freqs, file.path(dir_resp, paste0("SI_counts_descriptives_N", N, ".csv")))
cat("Descriptive sample N:", N, "\n")

# ---- mobility: country of birth (SD3) vs country of residence (SD4) ----------------------------
cmap <- read_csv(country_map_file, show_col_types = FALSE) %>%
  filter(!is.na(country_code)) %>% transmute(code = as.character(qualtrics_code), country_name)
v_birth <- pick("^sd3_in_which_country_were_you_born")[1]
v_res   <- pick("^sd4_in_which_country_do_you_currently_live")[1]
mob <- d %>%
  transmute(birth = .data[[v_birth]], res = .data[[v_res]]) %>%
  left_join(cmap, by = c(birth = "code")) %>% rename(birth_country = country_name) %>%
  left_join(cmap, by = c(res = "code"))   %>% rename(res_country = country_name) %>%
  filter(!is.na(birth_country), !is.na(res_country))          # both countries answered
moved <- filter(mob, birth_country != res_country)
cat(sprintf("Mobility: %.1f%% of %d respondents live outside their country of birth\n",
            100 * nrow(moved) / nrow(mob), nrow(mob)))
mobility <- count(mob, country = birth_country, name = "born_n") %>%
  full_join(count(mob,   country = res_country,   name = "resident_n"),            by = "country") %>%
  full_join(count(moved, country = birth_country, name = "left_country_of_birth"), by = "country") %>%
  full_join(count(moved, country = res_country,   name = "arrived_from_abroad"),   by = "country") %>%
  mutate(across(-country, ~ replace_na(.x, 0L)), net = arrived_from_abroad - left_country_of_birth) %>%
  arrange(desc(net))
write_csv(mobility, file.path(dir_resp, paste0("SI_mobility_SD3_birth_vs_SD4_residence_N", N, ".csv")))
