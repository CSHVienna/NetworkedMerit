############################################################
# 01_prepare_data.R
# Qualtrics export -> analysis data
#   1. read the survey (consenting, eligible, answered first block)
#   2. attach country codes and the country-level indicators
#   3. reshape to one row per respondent x vignette and parse the candidate
#      attributes from the Qualtrics column headers; code attributes as
#      differences (candidate 1 minus candidate 2)
#   4. build the four country-level indices (z-scored across countries)
# Output (local only, contains respondent-level data - do NOT share):
#   data/work/hiring_long.rds, data/work/country_level.rds
# Shared output: results/pre/predicted_probabilities/fig3_country_indices.csv
# Needs data/survey/responses/<Qualtrics csv> (not shared, see README).
############################################################
source("code/scripts_r/00_setup.R")

# =========================================================
# 1) Survey data: consenting, eligible respondents who answered the first block
# =========================================================

con <- dbConnect(duckdb())

dbExecute(con, "SET threads=1;")
dbExecute(con, "SET preserve_insertion_order=false;")
dbExecute(con, "SET memory_limit='2GB';")           # adjust to your machine
# Optional: enable temp dir for spill-to-disk operations
# dbExecute(con, "SET temp_directory='tmp_duckdb';")

dbExecute(con, sprintf("
CREATE OR REPLACE VIEW big_v AS
SELECT * FROM read_csv(
  '%s',
  delim=',',
  quote='\"', escape='\"',
  header=true,
  skip=1,                         -- first row are labels
  all_varchar=true,               -- avoid heavy type inference
  ignore_errors=true,
  null_padding=true,
  max_line_size=10000000,
  normalize_names=true,
  strict_mode=false
);", survey_file))


df <- dbGetQuery(con, "SELECT * FROM big_v")

setDT(df)

df <- df %>% select(-matches("^wp")) %>% 
  select(-matches("^fl"))


##rename gender
df <- df %>% rename(gender_resp=sd1_to_which_of_the_following_genders_do_you_identify_the_most_selected_choice)

###filtering out consenting
df <- df %>% filter(consent_1_if_you_wish_to_continue_please_check_all_the_boxes_that_apply_i_have_read_and_understood_the_consent_form_and_give_my_permission_to_participate_in_this_study==1)

df <- df %>% filter(consent_2_if_you_wish_to_continue_please_check_all_the_boxes_that_apply_i_am_currently_a_phd_student_or_hold_a_phd_or_i_am_either_a_postdoc_or_an_untenured_tenured_or_tenuretrack_faculty==1)

df <- df %>% filter(!is.na(gender_resp))

# =========================================================
# 2) Country codes and country-level indicators
# =========================================================
# Respondent's country of RESIDENCE (SD4) -> standardised country name / ISO3 code, mapped via the Qualtrics code
country_map <- read_csv(country_map_file, show_col_types = FALSE) %>%
  filter(!is.na(country_code)) %>%                          # drops -99 (no answer)
  transmute(country = as.numeric(qualtrics_code), country_code, country_name)

df <- df %>%
  mutate(country = as.numeric(as.character(sd4_in_which_country_do_you_currently_live))) %>%
  left_join(country_map, by = "country")
stopifnot(!anyDuplicated(country_map$country))

# country-level indicators (standardised names; one row per country). Join by ISO3 code if available.
country_data <- read_csv(indicator_file, show_col_types = FALSE)
join_key <- if ("country_code" %in% names(country_data)) "country_code" else "country_name"
if (join_key == "country_code") country_data <- select(country_data, -any_of("country_name"))
stopifnot(!anyDuplicated(country_data[[join_key]]))
df <- left_join(df, country_data, by = join_key)

# check: respondents whose country is not covered by the mapping / the indicator file
df %>% filter(!is.na(country)) %>% distinct(response_id, country_name, owid_rule_of_law) %>%
  summarise(n_resp = n(), no_name = sum(is.na(country_name)), no_rule_of_law = sum(is.na(owid_rule_of_law))) %>%
  print()

# =========================================================
# 3) Long format: one row per respondent x vignette, parse candidate attributes
# =========================================================
id_col <- grep("^(response_id|respondent_id|id)$", names(df), value = TRUE, ignore.case = TRUE)[1]
stopifnot(!is.na(id_col))
qid_cols <- grep("imagine_a_situation_in_which_you",
                 names(df),
                 value = TRUE,
                 ignore.case = TRUE)
df_long_hiring <- melt(
  df,
  id.vars      = id_col,
  measure.vars = qid_cols,
  variable.name = "qid_varname",   # FULL header text stays here
  value.name    = "choice",
  variable.factor = FALSE
)

df_long_hiring <- df_long_hiring %>%
  left_join(df %>% select(all_of(id_col), gender_resp, country,
                          owid_rule_of_law, eiu_democracy_index,
                          hofstede_idv, hofstede_pdi,
                          wjp_rol_absence_of_corruption,
                          wvs_traditional_vs_secular), by = id_col)

df_long_hiring <- df_long_hiring %>% filter(!is.na(choice)) %>% filter(choice != -99)

# --- attributes as before -----------------------------------------------------
ATTR <- c(
  "gender",
  "lives_in_the_same_country_as_you",
  "graduated_at_a_highly_ranked_university",
  "number_of_years_since_graduation",
  "number_of_citations_in_total",
  "referred_to_you_by_someone_who_you_trust",
  "worked_with_a_prestigious_scholar",
  "worked_with_an_ethically_questionable_scholar"
)

# --- helpers -----------------------------------------------------------------
clean_txt <- function(x){
  x <- tolower(x)
  x <- gsub("[^a-z0-9]+", "_", x)
  x <- gsub("_+", "_", x)
  x <- sub("^_|_$", "", x)
  x
}

trim_tail <- function(x){
  # cut any trailing "which ... candidates ... hire" bit
  sub("(which_.*?(candidate|candidates).*?hire.*)$", "", x)
}

# pull the first two matches of a regex pattern; if one value, duplicate
grab_two <- function(seg, pat){
  s <- clean_txt(seg)
  # small normalization for citations: ensure a separator when two 'about+number' chunks touch
  s <- gsub("(about_\\d+(?:_\\d{3})?)(about_)", "\\1_\\2", s, perl = TRUE)
  vals <- str_extract_all(s, pat, simplify = FALSE)[[1]]
  if (length(vals) == 0) return(c(NA_character_, NA_character_))
  vals <- gsub("_", " ", vals)
  if (length(vals) == 1) return(c(vals[1], vals[1]))
  c(vals[1], vals[2])
}

# --- attribute-aware splitter using grab_two ---------------------------------

split_two <- function(seg, attr){
  seg <- clean_txt(seg)
  as_space <- function(z) gsub("_", " ", z)
  
  yesno2 <- function(s){
    m <- stringr::str_match(s, "^(yes|no)(yes|no)$"); if (!is.na(m[1,1])) return(m[1,2:3])
    m <- stringr::str_match(s, "^(yes|no)_(yes|no)$"); if (!is.na(m[1,1])) return(m[1,2:3])
    m <- stringr::str_match(s, "^(no|yes)(no|yes)$"); if (!is.na(m[1,1])) return(m[1,2:3])
    m <- stringr::str_match(s, "^(no|yes)_(no|yes)$"); if (!is.na(m[1,1])) return(m[1,2:3])
    NULL
  }
  
  # 1) Lives in same country (yes/no)
  if (attr == "lives_in_the_same_country_as_you"){
    m <- yesno2(seg); if (!is.null(m)) return(as_space(m))
    if (seg %in% c("yes","no")) return(rep(as_space(seg), 2))
  }
  
  # 2) Gender (male/female)
  if (attr == "gender"){
    m <- stringr::str_match(seg, "^(male|female)(male|female)$"); if (!is.na(m[1,1])) return(as_space(m[1,2:3]))
    m <- stringr::str_match(seg, "^(male|female)_(male|female)$"); if (!is.na(m[1,1])) return(as_space(m[1,2:3]))
    if (seg %in% c("male","female")) return(rep(as_space(seg), 2))
  }
  
  # 3) Graduated at a highly ranked university (yes/no)
  if (attr == "graduated_at_a_highly_ranked_university"){
    m <- yesno2(seg); if (!is.null(m)) return(as_space(m))
    if (seg %in% c("yes","no")) return(rep(as_space(seg), 2))
  }
  
  # 4) Years since graduation: two values or shared single (e.g., 10_years20_years / 3_years)
  if (attr == "number_of_years_since_graduation"){
    m2 <- stringr::str_match(seg, "^(\\d+_years?)[_]?((\\d+_years?))$"); 
    if (!is.na(m2[1,1])) return(as_space(m2[1,2:3]))
    m1 <- stringr::str_match(seg, "^(\\d+_years?)$");                  
    if (!is.na(m1[1,1])) return(rep(as_space(m1[1,2]), 2))
  }
  
  # 5) Citations: remove fuzzy prefixes; then extract EITHER '5_000' AS ONE TOKEN OR '5000'
  if (attr == "number_of_citations_in_total"){
    s <- gsub("(?i)\\b(about|approx|approximately|around|~)\\b[_ ]*", "", seg, perl = TRUE)
    # Prefer grouped numbers like 5_000; else take full digit run like 5000
    nums <- stringr::str_extract_all(s, "(?:\\d{1,3}(?:_\\d{3})+|\\d+)", simplify = FALSE)[[1]]
    if (length(nums) == 0) return(c(NA_character_, NA_character_))
    nums <- gsub("_", "", nums)  # normalize "5_000" -> "5000"
    if (length(nums) == 1) return(c(nums[1], nums[1]))
    return(nums[1:2])
  }
  
  # 6) Referred / Prestigious / Unethical (yes/no; allow single shared)
  if (attr %in% c("referred_to_you_by_someone_who_you_trust",
                  "worked_with_a_prestigious_scholar",
                  "worked_with_an_ethically_questionable_scholar")){
    m <- yesno2(seg); if (!is.null(m)) return(as_space(m))
    if (seg %in% c("yes","no")) return(rep(as_space(seg), 2))
  }
  
  # 7) Fallback: split tokens in half
  toks <- unlist(strsplit(seg, "_")); toks <- toks[toks != ""]
  if (length(toks) == 1) return(rep(as_space(toks[1]), 2))
  mid <- floor(length(toks)/2)
  c(paste(toks[1:mid], collapse = " "), paste(toks[(mid+1):length(toks)], collapse = " "))
}

# --- main header parser -------------------------------------------------------
parse_qid_header <- function(colname, attrs = ATTR){
  h <- clean_txt(colname)
  s <- sub(".*candidate_1candidate_2", "", h)
  if (identical(s, h)) stop("Marker 'candidate_1candidate_2' not found in header.")
  s <- trim_tail(s)
  
  # find attribute spans then slice the segment after each attribute name
  pos <- sapply(attrs, function(a) { m <- regexpr(a, s, fixed = TRUE); as.integer(m) })
  keep <- which(pos > 0); attrs <- attrs[keep]; pos <- pos[keep]
  ord <- order(pos); attrs <- attrs[ord]; pos <- pos[ord]
  
  out <- list()
  for (i in seq_along(attrs)) {
    a <- attrs[i]
    start <- pos[i] + nchar(a)
    end   <- if (i < length(attrs)) pos[i+1] - 1 else nchar(s)
    seg   <- substr(s, start, end)
    seg   <- gsub("^_|_$", "", clean_txt(trim_tail(seg)))
    vals  <- split_two(seg, a)
    out[[paste0(a, "_cand1")]] <- vals[1]
    out[[paste0(a, "_cand2")]] <- vals[2]
  }
  as.data.frame(out, stringsAsFactors = FALSE, optional = TRUE)
}


designs <- unique(df_long_hiring[, .(qid_varname)])
designs <- designs[, parse_qid_header(qid_varname), by = qid_varname]

# 'designs' now has one row per qid_varname with all cand1/cand2 attributes
# Example:
# qid_varname | gender_cand1 | gender_cand2 | lives_in_the_same_country_as_you_cand1 | lives_..._cand2 | ...

# Merge these designs back into your long dataset
df_long_hiring <- merge(df_long_hiring, designs, by = "qid_varname", all.x = TRUE)
df_long_hiring <- df_long_hiring %>%
           mutate(vignette_id = row_number(),
                  gender_cand1_recoded=case_when(gender_cand1=="male" & gender_cand2=="female"~-1,
                                   gender_cand1=="female" & gender_cand2=="male"~1,
                                   TRUE~0),
                  gender_cand2_recoded=case_when(gender_cand2=="male" & gender_cand1=="female"~1,
                                                 gender_cand2=="female" & gender_cand1=="male"~-1,
                                                 TRUE~0),
                  lives_in_the_same_country_as_you_cand1_recoded=
                    case_when(lives_in_the_same_country_as_you_cand1=="no" & lives_in_the_same_country_as_you_cand2=="yes"~-1,
                              lives_in_the_same_country_as_you_cand1=="yes" & lives_in_the_same_country_as_you_cand2=="no"~1,
                                                 TRUE~0),
                  lives_in_the_same_country_as_you_cand2_recoded=
                    case_when(lives_in_the_same_country_as_you_cand2=="no" & lives_in_the_same_country_as_you_cand1=="yes"~-1,
                              lives_in_the_same_country_as_you_cand2=="yes" & lives_in_the_same_country_as_you_cand1=="no"~1,
                              TRUE~0),
                  graduated_at_a_highly_ranked_university_cand1_recoded=
                    case_when(graduated_at_a_highly_ranked_university_cand1=="no" & graduated_at_a_highly_ranked_university_cand2=="yes"~-1,
                              graduated_at_a_highly_ranked_university_cand1=="yes" & graduated_at_a_highly_ranked_university_cand2=="no"~1,
                              TRUE~0),
                  graduated_at_a_highly_ranked_university_cand2_recoded=
                    case_when(graduated_at_a_highly_ranked_university_cand2=="no" & graduated_at_a_highly_ranked_university_cand1=="yes"~-1,
                              graduated_at_a_highly_ranked_university_cand2=="yes" & graduated_at_a_highly_ranked_university_cand1=="no"~1,
                              TRUE~0),
                  referred_to_you_by_someone_who_you_trust_cand1_recoded=
                    case_when(referred_to_you_by_someone_who_you_trust_cand1=="no" & referred_to_you_by_someone_who_you_trust_cand2=="yes"~-1,
                              referred_to_you_by_someone_who_you_trust_cand1=="yes" & referred_to_you_by_someone_who_you_trust_cand2=="no"~1,
                              TRUE~0),
                  referred_to_you_by_someone_who_you_trust_cand2_recoded=
                    case_when(referred_to_you_by_someone_who_you_trust_cand2=="no" & referred_to_you_by_someone_who_you_trust_cand1=="yes"~-1,
                              referred_to_you_by_someone_who_you_trust_cand2=="yes" & referred_to_you_by_someone_who_you_trust_cand1=="no"~1,
                              TRUE~0),
                  worked_with_a_prestigious_scholar_cand1_recoded=
                    case_when(worked_with_a_prestigious_scholar_cand1=="no" & worked_with_a_prestigious_scholar_cand2=="yes"~-1,
                              worked_with_a_prestigious_scholar_cand1=="yes" & worked_with_a_prestigious_scholar_cand2=="no"~1,
                              TRUE~0),
                  worked_with_a_prestigious_scholar_cand2_recoded=
                    case_when(worked_with_a_prestigious_scholar_cand2=="no" & worked_with_a_prestigious_scholar_cand1=="yes"~-1,
                              worked_with_a_prestigious_scholar_cand2=="yes" & worked_with_a_prestigious_scholar_cand1=="no"~1,
                              TRUE~0),
                  worked_with_an_ethically_questionable_scholar_cand1_recoded=
                    case_when(worked_with_an_ethically_questionable_scholar_cand1=="no" & worked_with_an_ethically_questionable_scholar_cand2=="yes"~-1,
                              worked_with_an_ethically_questionable_scholar_cand1=="yes" & worked_with_an_ethically_questionable_scholar_cand2=="no"~1,
                              TRUE~0),
                  worked_with_an_ethically_questionable_scholar_cand2_recoded=
                    case_when(worked_with_an_ethically_questionable_scholar_cand2=="no" & worked_with_an_ethically_questionable_scholar_cand1=="yes"~-1,
                              worked_with_an_ethically_questionable_scholar_cand2=="yes" & worked_with_an_ethically_questionable_scholar_cand1=="no"~1,
                              TRUE~0),
                  number_of_years_since_graduation_cand1_recoded=
                    case_when(number_of_years_since_graduation_cand1=="3 years" & number_of_years_since_graduation_cand2=="20 years"~-2,
                              number_of_years_since_graduation_cand1=="3 years" & number_of_years_since_graduation_cand2=="10 years"~-1,
                              number_of_years_since_graduation_cand1=="10 years" & number_of_years_since_graduation_cand2=="20 years"~-1,
                              number_of_years_since_graduation_cand2=="3 years" & number_of_years_since_graduation_cand1=="20 years"~2,
                              number_of_years_since_graduation_cand2=="3 years" & number_of_years_since_graduation_cand1=="10 years"~1,
                              number_of_years_since_graduation_cand2=="10 years" & number_of_years_since_graduation_cand1=="20 years"~1,
                              TRUE~0),
                  number_of_years_since_graduation_cand2_recoded=
                    case_when(number_of_years_since_graduation_cand2=="3 years" & number_of_years_since_graduation_cand1=="20 years"~-2,
                              number_of_years_since_graduation_cand2=="3 years" & number_of_years_since_graduation_cand1=="10 years"~-1,
                              number_of_years_since_graduation_cand2=="10 years" & number_of_years_since_graduation_cand1=="20 years"~-1,
                              number_of_years_since_graduation_cand1=="3 years" & number_of_years_since_graduation_cand2=="20 years"~2,
                              number_of_years_since_graduation_cand1=="3 years" & number_of_years_since_graduation_cand2=="10 years"~1,
                              number_of_years_since_graduation_cand1=="10 years" & number_of_years_since_graduation_cand2=="20 years"~1,
                              TRUE~0),
                  number_of_citations_in_total_cand1_recoded = case_when(
                    # 1. HANDLE TIES FIRST (Corrects the 0 category)
                    number_of_citations_in_total_cand1 == number_of_citations_in_total_cand2 ~ 0,
                    
                    # 2. Strong Difference (-2 / 2)
                    number_of_citations_in_total_cand1 < 500 & number_of_citations_in_total_cand2 > 500 ~ -2,
                    number_of_citations_in_total_cand2 < 500 & number_of_citations_in_total_cand1 > 500 ~ 2,
                    
                    # 3. Moderate Difference (-1 / 1)
                    # Since we handled ties above, we don't need complex ranges, just simple comparisons
                    number_of_citations_in_total_cand1 < number_of_citations_in_total_cand2 ~ -1,
                    number_of_citations_in_total_cand1 > number_of_citations_in_total_cand2 ~ 1,
                    
                    TRUE ~ 0
                  ),
                  
                  number_of_citations_in_total_cand2_recoded = case_when(
                    # 1. HANDLE TIES FIRST
                    number_of_citations_in_total_cand1 == number_of_citations_in_total_cand2 ~ 0,
                    
                    # 2. Strong Difference
                    number_of_citations_in_total_cand2 < 500 & number_of_citations_in_total_cand1 > 500 ~ -2,
                    number_of_citations_in_total_cand1 < 500 & number_of_citations_in_total_cand2 > 500 ~ 2,
                    
                    # 3. Moderate Difference
                    number_of_citations_in_total_cand2 < number_of_citations_in_total_cand1 ~ -1,
                    number_of_citations_in_total_cand2 > number_of_citations_in_total_cand1 ~ 1,
                    
                    TRUE ~ 0
                  )
           )




# one row per vignette (candidate 1 vs candidate 2 differences)
df_long_hiring_long <- melt(
  df_long_hiring,
  id.vars = c("response_id", "qid_varname", "choice", "vignette_id", "gender_resp", "country",
              "owid_rule_of_law", "eiu_democracy_index", "hofstede_idv", "hofstede_pdi",
              "wvs_traditional_vs_secular", "wjp_rol_absence_of_corruption"),
  measure.vars = patterns(
    gender    = "^gender_cand[12]_recoded$",
    lives = "^lives_in_the_same_country_as_you_cand[12]_recoded$",
    graduated = "^graduated_at_a_highly_ranked_university_cand[12]_recoded$",
    exp = "^number_of_years_since_graduation_cand[12]_recoded$",
    citations = "^number_of_citations_in_total_cand[12]_recoded$",
    ref = "^referred_to_you_by_someone_who_you_trust_cand[12]_recoded$",
    prest = "^worked_with_a_prestigious_scholar_cand[12]_recoded$",
    ethics = "^worked_with_an_ethically_questionable_scholar_cand[12]_recoded$"
  ),
  variable.name = "candidate")

features <- c("gender", "lives","graduated","exp","citations","ref","prest","ethics")

df_long_hiring_long <- df_long_hiring_long %>%
  mutate(candidate_id=row_number(),
         gender=factor(gender, levels = c(0, 1, -1)),
         lives=factor(lives, levels = c(0, 1, -1)),
         graduated=factor(graduated, levels = c(0, 1, -1)),
         ref=factor(ref, levels = c(0, 1, -1)),
         prest=factor(prest, levels = c(0, 1, -1)),
         ethics=factor(ethics, levels = c(0, 1, -1)),
         exp=factor(exp, levels = c(0, 2, 1,-1,-2)),
         citations=factor(citations, levels = c(0, 2, 1,-1,-2)),
         gender_resp=as.factor(gender_resp),
         choice_ori=as.factor(choice),
         choice=case_when(candidate==1 & choice==1~1,
                          candidate==2 & choice==2~1,
                          TRUE~0),
         choice=as.factor(choice),
         ) %>% filter(candidate==1)

df_long_hiring_long <- df_long_hiring_long %>% 
  mutate(
    # 1. Safely convert factor to numeric via character
    # 2. Assign NA to anything not 1 or 2 (catching -99, 3, 4, 5)
    gender_resp_bin = case_when(
      as.numeric(as.character(gender_resp)) == 1 ~ 1,
      as.numeric(as.character(gender_resp)) == 2 ~ 2,
      TRUE ~ NA_real_ 
    ),
    
    # 3. Convert to factor with labels for the model
    # Assuming 1 = Male, 2 = Female (Adjust labels if 1 = Female)
    gender_resp_bin = factor(gender_resp_bin, 
                             levels = c(1, 2), 
                             labels = c("Male", "Female"))
  )


df_long_hiring_long <- df_long_hiring_long %>%
  mutate(    choice_num = as.numeric(as.character(choice)),

    gender_homo = case_when(
      gender_resp_bin == "Male"   & gender ==  1 ~ "Same gender",
      gender_resp_bin == "Female" & gender == -1 ~ "Same gender",
      
      gender_resp_bin == "Male"   & gender == -1 ~ "Different gender",
      gender_resp_bin == "Female" & gender ==  1 ~ "Different gender",
      
      gender == 0 ~ "Gender-neutral",
      
      TRUE ~ NA_character_
    ),
    gender_homo = factor(
      gender_homo,
      levels = c("Gender-neutral", "Same gender", "Different gender")
    )
  )

# =========================================================
# 4) Country-level indices (one value per country, z-scored ACROSS COUNTRIES)
# =========================================================
country_level <- df_long_hiring_long %>%
  filter(!is.na(country)) %>%
  distinct(country, wjp_rol_absence_of_corruption, owid_rule_of_law, eiu_democracy_index,
           hofstede_idv, hofstede_pdi, wvs_traditional_vs_secular)
stopifnot(!anyDuplicated(country_level$country))

country_level <- country_level %>%
  mutate(
    # universalism: mean of the three z-scored indicators (not re-standardised)
    universalism_index = rowMeans(
      cbind(scale(wjp_rol_absence_of_corruption)[, 1],
            scale(owid_rule_of_law)[, 1],
            scale(eiu_democracy_index)[, 1]),
      na.rm = TRUE),
    # collectivism: reverse-coded individualism (higher = more collectivist)
    collectivism_index   = -scale(hofstede_idv)[, 1],
    # power distance: higher = more acceptance of unequal power
    powerdistance_index  = scale(hofstede_pdi)[, 1],
    # traditionalism: reverse-coded WVS traditional-vs-secular score (higher = more traditional)
    traditionalism_index = -scale(wvs_traditional_vs_secular)[, 1]
  ) %>%
  mutate(across(c(universalism_index, collectivism_index, powerdistance_index, traditionalism_index),
                ~ ifelse(is.nan(.x), NA_real_, .x)))

df_long_hiring_long <- df_long_hiring_long %>%
  left_join(country_level %>% select(country, universalism_index, collectivism_index,
                                     powerdistance_index, traditionalism_index),
            by = "country") %>%
  mutate(choice_num = as.numeric(as.character(choice)))

# analytic sample: keep only complete vignette evaluations (outcome and all eight attributes);
# respondents without any complete evaluation drop out (-> 5,883 respondents, 50,522 evaluations)
df_long_hiring_long <- df_long_hiring_long %>%
  filter(!is.na(choice),
         if_all(c(gender_homo, lives, graduated, exp, citations, ref, prest, ethics), ~ !is.na(.x)))

# country-level values (for maps / bar plots)
country_names <- df %>% as_tibble() %>% distinct(country, country_name)
country_n <- df_long_hiring_long %>% distinct(response_id, country) %>% count(country, name = "n_respondents")
country_level %>%
  left_join(country_names, by = "country") %>%
  left_join(country_n, by = "country") %>%
  select(country_name, n_respondents, universalism_index, collectivism_index,
         powerdistance_index, traditionalism_index,
         hofstede_idv, hofstede_pdi, wvs_traditional_vs_secular,
         wjp_rol_absence_of_corruption, owid_rule_of_law, eiu_democracy_index) %>%
  write.csv(file.path(dir_predprob, "fig3_country_indices.csv"), row.names = FALSE)

# sanity check: each index should have mean ~0 and range of roughly +/- 2
df_long_hiring_long %>%
  summarise(across(c(universalism_index, collectivism_index, powerdistance_index, traditionalism_index),
                   list(min = ~min(.x, na.rm = TRUE), max = ~max(.x, na.rm = TRUE)))) %>%
  as_tibble() %>%
  print(width = Inf)


# ---- save for scripts 02-04 ---------------------------------------------------
saveRDS(df_long_hiring_long, file.path(dir_work, "hiring_long.rds"))
saveRDS(country_level %>% left_join(country_names, by = "country") %>% left_join(country_n, by = "country"),
        file.path(dir_work, "country_level.rds"))
cat("Respondents:", n_distinct(df_long_hiring_long$response_id),
    "| vignette rows:", nrow(df_long_hiring_long), "\n")

# ---- internal consistency of the three universalism indicators (reported in Methods: alpha, average r) ----
uni_items <- country_level %>% select(wjp_rol_absence_of_corruption, owid_rule_of_law, eiu_democracy_index)
print(psych::alpha(as.data.frame(uni_items), check.keys = TRUE)$total)   # std.alpha, average_r
