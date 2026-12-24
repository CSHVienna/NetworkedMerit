source("code/scripts_r/00_setup.R")   # root, paths, packages, table_sample
############################################################
# 06_sample_composition_table.R
# SI sample composition table (Table A5)
# Sample set by table_sample in 00_setup.R: "analytic" (default; 5,883 respondents with at least
# one complete vignette rating) or "assigned" (6,031 consenting, eligible respondents who answered
# the socio-demographic block and were assigned to the hiring experiment, FL_53 -> FL_79).
# Input : survey export (not shared); data/work/hiring_long.rds (from 01_prepare_data.R) if table_sample = "analytic"
# Output: results/post/latex/sample_composition/sample_composition_table.tex ;
#         results/pre/respondents_summary/sample_composition_{table,age_summary,country_full}.csv
############################################################

library(DBI)
library(duckdb)
library(dplyr)
library(tidyr)
library(purrr)
library(stringr)
library(readr)

# ---- settings ------------------------------------------------------------

survey_year   <- 2025                        # used to turn birth year into age
min_country_n <- 100                         # countries below this -> "Other countries" (0 = keep all)
min_area_n    <- 0                           # 0 = show all listed subfields (no pooling)

# ---- read only the columns we need --------------------------------------
con <- dbConnect(duckdb())
dbExecute(con, "SET threads=1;")
dbExecute(con, "SET memory_limit='2GB';")
dbExecute(con, sprintf("
CREATE OR REPLACE VIEW big_v AS
SELECT * FROM read_csv(
  '%s',
  delim=',', quote='\"', escape='\"', header=true, skip=1,
  all_varchar=true, ignore_errors=true, null_padding=true,
  max_line_size=10000000, normalize_names=true, strict_mode=false
);", survey_file))

all_names <- names(dbGetQuery(con, "SELECT * FROM big_v LIMIT 0"))

pick <- function(pattern, exclude = "_text$") {
  x <- grep(pattern, all_names, value = TRUE)
  x <- x[!grepl(exclude, x)]
  stopifnot(length(x) == 1)
  x
}

v_consent1 <- grep("^consent_1_", all_names, value = TRUE)
v_consent2 <- grep("^consent_2_", all_names, value = TRUE)
v_gender   <- pick("^sd1_to_which_of_the_following_genders")
v_birth    <- pick("^sd2_in_what_year_were_you_born")
v_country  <- pick("^sd4_in_which_country_do_you_currently_live")
v_rank     <- pick("^ac8_which_of_the_below_categories")
v_area     <- pick("^ac9_what_is_the_main_area_of_your_research_selected_choice")

# block randomizer FL_53: FL_79 = hiring vignette experiment, FL_16 = the other (perceived fairness) experiment
v_hiring   <- grep("^fl_53_do_fl_79", all_names, value = TRUE)
stopifnot(length(v_hiring) == 1)

cols <- c("response_id", v_consent1, v_consent2, v_gender, v_birth, v_country, v_rank, v_area, v_hiring)
raw <- dbGetQuery(con, sprintf("SELECT %s FROM big_v",
                               paste0('"', cols, '"', collapse = ", ")))
dbDisconnect(con, shutdown = TRUE)

names(raw) <- c("response_id", "consent1", "consent2", "gender_code",
                "birth_code", "country_code", "rank_code", "area_code", "hiring_assigned")

# ---- sample: consented + eligible + answered the first questions
#      AND randomly assigned to the hiring vignette experiment (FL_79) ------
df <- raw %>%
  filter(consent1 == "1", consent2 == "1", !is.na(gender_code), gender_code != "",
         hiring_assigned == "1")

# sample set in 00_setup.R (table_sample): "assigned" = 6,031, "analytic" = 5,883 (needs 01_prepare_data.R)
cat("Assigned to the hiring experiment:", nrow(df), "\n")          # 6,031
if (table_sample == "analytic") {
  analytic_ids <- readRDS(file.path(dir_work, "hiring_long.rds")) %>% distinct(response_id) %>% pull(response_id)
  df <- df %>% filter(response_id %in% analytic_ids)
}
N <- nrow(df)
cat("Analytic sample:", N, "\n")                                    # 5,883

# ---- labels --------------------------------------------------------------
country_lut <- read_csv(country_file, show_col_types = FALSE) %>%
  transmute(country_code = as.character(code), Country = country)

gender_lut <- c("1" = "Male", "2" = "Female", "3" = "Non-binary",
                "4" = "Other", "5" = "Prefer not to disclose", "-99" = "Skipped")

rank_lut <- c("1" = "Full Professor", "2" = "Associate professor",
              "3" = "Assistant professor", "4" = "Lecturer, Instructor",
              "5" = "Senior researcher", "6" = "Post-doctoral researcher",
              "7" = "Visiting researcher", "8" = "PhD student", "9" = "Other")

# AC9 codes follow the order of the survey list (survey_instrument_v3.pdf);
# codes 2 and 3 do not occur in the data
area_lut <- c(
  "1" = "Agricultural and Biological Sciences", "4" = "Arts and Humanities",
  "5" = "Biochemistry, Genetics and Molecular Biology",
  "6" = "Business, Management and Accounting", "7" = "Chemical Engineering",
  "8" = "Chemistry", "9" = "Computer Science", "10" = "Decision Sciences",
  "11" = "Dentistry", "12" = "Earth and Planetary Sciences",
  "13" = "Economics, Econometrics and Finance", "14" = "Energy",
  "15" = "Engineering", "16" = "Environmental Science", "17" = "Health Professions",
  "18" = "Immunology and Microbiology", "19" = "Materials Science",
  "20" = "Mathematics", "21" = "Medicine", "22" = "Multidisciplinary",
  "23" = "Neuroscience", "24" = "Nursing",
  "25" = "Pharmacology, Toxicology and Pharmaceutics",
  "26" = "Physics and Astronomy", "27" = "Psychology", "28" = "Social Sciences",
  "29" = "Veterinary", "30" = "Other")

df <- df %>%
  left_join(country_lut, by = "country_code") %>%
  mutate(
    Country = case_when(
      is.na(country_code) | country_code == "" ~ NA_character_,
      country_code == "-99"                    ~ "Skipped",
      is.na(Country)                           ~ "Unknown code",
      TRUE                                     ~ Country),
    Gender = unname(gender_lut[gender_code]),
    # SD2 is stored as an index: birth year = 1899 + code (Qualtrics recode, e.g. 84 -> 1983)
    birth_num  = suppressWarnings(as.integer(birth_code)),
    birth_year = if_else(!is.na(birth_num) & birth_num > 0, 1899L + birth_num, NA_integer_),
    Age        = survey_year - birth_year,
    Age        = if_else(Age >= 20 & Age <= 100, Age, NA_integer_),   # drop implausible values
    `Age group` = cut(Age, breaks = c(0, 35, 45, 55, 65, 75, Inf), right = FALSE,
                      labels = c("<35", "35-44", "45-54", "55-64", "65-74", "75+")),
    `Academic rank` = case_when(
      is.na(rank_code) | rank_code == "" ~ NA_character_,
      rank_code == "-99"                 ~ "Skipped",
      TRUE                               ~ unname(rank_lut[rank_code])),
    `Research area (subfield)` = case_when(
      is.na(area_code) | area_code == "" ~ NA_character_,
      area_code == "-99"                 ~ "Skipped",
      TRUE                               ~ unname(area_lut[area_code]))
  )

# collapse small countries
if (min_country_n > 0) {
  big <- df %>% count(Country) %>%
    filter(n >= min_country_n | Country %in% c("Skipped")) %>% pull(Country)
  df <- df %>% mutate(Country_tab = if_else(is.na(Country) | Country %in% big,
                                            Country, "Other countries"))
} else {
  df <- df %>% mutate(Country_tab = Country)
}

# collapse small subfields into the existing "Other" category
area_col <- "Research area (subfield)"
if (min_area_n > 0) {
  big_area <- df %>% count(.data[[area_col]]) %>%
    filter(n >= min_area_n) %>% pull(1)
  df <- df %>% mutate(Area_tab = if_else(is.na(.data[[area_col]]) |
                                           .data[[area_col]] %in% c(big_area, "Skipped"),
                                         .data[[area_col]], "Other"))
} else {
  df <- df %>% mutate(Area_tab = .data[[area_col]])
}

# ---- table builder -------------------------------------------------------
tail_levels <- c("Not answered", "Skipped", "Other countries", "Other")

tab_one <- function(d, v, label = v, keep_order = FALSE) {
  out <- d %>%
    mutate(Category = coalesce(as.character(.data[[v]]), "Not answered")) %>%
    count(Category, name = "n") %>%
    mutate(Variable = label, Percent = round(100 * n / N, 1))
  if (keep_order) {
    out <- out %>% arrange(match(Category, c(levels(d[[v]]), "Not answered")))
  } else {
    out <- out %>% arrange(Category %in% tail_levels, desc(n))
  }
  out %>% select(Variable, Category, n, Percent)
}

sample_table <- bind_rows(
  tab_one(df, "Gender"),
  tab_one(df, "Age group", "Age", keep_order = TRUE),
  tab_one(df, "Country_tab", "Country of residence"),
  tab_one(df, "Academic rank"),
  tab_one(df, "Area_tab", "Research area (subfield)")
)

# age summary (plausible values only)
age_summary <- df %>%
  summarise(N = N, N_age = sum(!is.na(Age)), Mean = round(mean(Age, na.rm = TRUE), 1),
            SD = round(sd(Age, na.rm = TRUE), 1), Median = median(Age, na.rm = TRUE),
            Min = min(Age, na.rm = TRUE), Max = max(Age, na.rm = TRUE))

print(tibble::as_tibble(sample_table), n = Inf)
print(age_summary)

# full (uncollapsed) country table
country_full <- tab_one(df, "Country", "Country of residence")

# ---- LaTeX table ---------------------------------------------------------
library(kableExtra)

tex_df <- sample_table %>%
  mutate(Category = str_replace_all(Category, c("&" = "\\\\&", "%" = "\\\\%", "_" = "\\\\_")),
         n = format(n, big.mark = ","),
         Percent = sprintf("%.1f", Percent))

tex_tab <- kbl(tex_df %>% select(Category, n, Percent),
               format = "latex", booktabs = TRUE, longtable = TRUE, escape = FALSE,
               align = c("l", "r", "r"),
               col.names = c("", "N", "\\%"),
               caption = sprintf(paste0("Sample composition: analytic sample (respondents who answered the ",
                                        "socio-demographic questions and completed at least one vignette) ",
                                        "($N$ = %s)."), format(N, big.mark = ",")),
               label = "tab:sample_composition") %>%
  kable_styling(latex_options = c("repeat_header"), font_size = 9) %>%
  pack_rows(index = table(factor(tex_df$Variable, levels = unique(tex_df$Variable))),
            bold = TRUE) %>%
  footnote(general = sprintf(paste0("Age: mean = %.1f, SD = %.1f (n = %s with valid birth year). ",
                                    "Percentages are shares of the full sample; ``Not answered'' ",
                                    "are respondents who left the survey before the item, ``Skipped'' ",
                                    "are respondents who saw the item but left it blank. Countries with ",
                                    "fewer than %d respondents are pooled."),
                             age_summary$Mean, age_summary$SD,
                             format(age_summary$N_age, big.mark = ","),
                             min_country_n),
           general_title = "Note: ", escape = FALSE)

writeLines(as.character(tex_tab), file.path(dir_tex_sample, "sample_composition_table.tex"))
cat(as.character(tex_tab))

write_csv(sample_table, file.path(dir_resp, "sample_composition_table.csv"))
write_csv(age_summary,  file.path(dir_resp, "sample_composition_age_summary.csv"))
write_csv(country_full, file.path(dir_resp, "sample_composition_country_full.csv"))
